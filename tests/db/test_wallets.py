import pytest
import pytest_asyncio
from conftest import TEST_ADDRESS_PREFIX, TEST_USERS

from polypings.db.repositories.users import UserRepository
from polypings.db.repositories.wallets import WalletRepository

pytestmark = pytest.mark.asyncio

TEAM, REGULAR = TEST_USERS  # the settings fixture makes TEAM a team member


def address(n: int) -> str:
    """A fake 42-character address that cleanup removes."""
    return f"{TEST_ADDRESS_PREFIX}{n:08x}"


async def rows(database, sql, params=()):
    async with database.connection() as conn:
        cursor = await conn.execute(sql, params)
        return await cursor.fetchall()


async def labels(database, telegram_id):
    result = await rows(
        database,
        "SELECT label FROM telegram_bot.tracked_wallets WHERE telegram_id = %s",
        (telegram_id,),
    )
    return [row["label"] for row in result]


async def wallet_count(database, addr):
    result = await rows(database, "SELECT id FROM telegram_bot.wallets WHERE address = %s", (addr,))
    return len(result)


@pytest_asyncio.fixture
async def wallets(database, settings):
    """A WalletRepository, with both fake users already saved."""
    users = UserRepository(database)
    await users.upsert(TEAM, "team_tester")
    await users.upsert(REGULAR, "regular_tester")
    return WalletRepository(database, settings)


async def test_add_returns_added(wallets):
    assert await wallets.add(REGULAR, address(1), "Whale") == "added"


async def test_two_users_share_one_wallet_row(wallets, database):
    assert await wallets.add(TEAM, address(1)) == "added"
    assert await wallets.add(REGULAR, address(1)) == "added"
    assert await wallet_count(database, address(1)) == 1


async def test_tracking_twice_is_duplicate(wallets, database):
    await wallets.add(REGULAR, address(1), "Whale")
    assert await wallets.add(REGULAR, address(1), "Other") == "duplicate"
    assert await labels(database, REGULAR) == ["Whale"]


async def test_regular_user_stops_at_8(wallets, database):
    for n in range(1, 9):
        assert await wallets.add(REGULAR, address(n)) == "added"
    assert await wallets.add(REGULAR, address(9)) == "limit"
    assert await wallet_count(database, address(9)) == 0


async def test_duplicate_wins_over_limit(wallets):
    for n in range(1, 9):
        await wallets.add(REGULAR, address(n))
    assert await wallets.add(REGULAR, address(1)) == "duplicate"


async def test_team_member_gets_more_than_8(wallets):
    for n in range(1, 10):
        assert await wallets.add(TEAM, address(n)) == "added"


async def test_same_label_ignoring_case_is_label_taken(wallets, database):
    await wallets.add(REGULAR, address(1), "Whale")
    assert await wallets.add(REGULAR, address(2), "whale") == "label_taken"
    assert await wallet_count(database, address(2)) == 0
    assert await labels(database, REGULAR) == ["Whale"]


async def test_unknown_user_raises(database, settings):
    wallets = WalletRepository(database, settings)
    with pytest.raises(ValueError):
        await wallets.add(REGULAR, address(1))
    assert await wallet_count(database, address(1)) == 0


async def test_label_is_cleaned_before_saving(wallets, database):
    await wallets.add(REGULAR, address(1), "  big \t\n whale ")
    await wallets.add(REGULAR, address(2), "   ")
    assert set(await labels(database, REGULAR)) == {"big whale", None}
