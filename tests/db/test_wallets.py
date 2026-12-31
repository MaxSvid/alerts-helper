import asyncio
import dataclasses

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


# add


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
    with pytest.raises(ValueError, match="unknown user"):
        await wallets.add(REGULAR, address(1))
    assert await wallet_count(database, address(1)) == 0


async def test_label_is_cleaned_before_saving(wallets, database):
    await wallets.add(REGULAR, address(1), "  big \t\n whale ")
    await wallets.add(REGULAR, address(2), "   ")
    assert set(await labels(database, REGULAR)) == {"big whale", None}


# remove and list


async def test_remove_then_remove_again(wallets):
    await wallets.add(REGULAR, address(1))
    assert await wallets.remove(REGULAR, address(1)) == "removed"
    assert await wallets.remove(REGULAR, address(1)) == "not_tracked"


async def test_removing_a_shared_wallet_keeps_it_for_the_other_user(wallets):
    await wallets.add(TEAM, address(1))
    await wallets.add(REGULAR, address(1))
    await wallets.remove(REGULAR, address(1))

    team_list = await wallets.list_for_user(TEAM)
    assert [row["address"] for row in team_list] == [address(1)]


async def test_list_shows_only_own_wallets_oldest_first(wallets):
    await wallets.add(TEAM, address(1), "Team whale")
    await wallets.add(REGULAR, address(2), "Second")
    await wallets.add(REGULAR, address(1), "First shared")

    assert await wallets.list_for_user(REGULAR) == [
        {"address": address(2), "label": "Second"},
        {"address": address(1), "label": "First shared"},
    ]


async def test_remove_leaves_the_other_wallets(wallets):
    await wallets.add(REGULAR, address(1))
    await wallets.add(REGULAR, address(2))
    await wallets.remove(REGULAR, address(1))

    assert await wallets.list_for_user(REGULAR) == [{"address": address(2), "label": None}]


async def test_parallel_adds_never_pass_the_limit(wallets, database, settings):
    limited = WalletRepository(database, dataclasses.replace(settings, max_wallets_per_user=3))

    # Open all 8 pool connections first, so the adds really run at the same time.
    barrier = asyncio.Barrier(8)

    async def hold_connection():
        async with database.connection():
            await barrier.wait()

    await asyncio.gather(*(hold_connection() for _ in range(8)))

    results = await asyncio.gather(*(limited.add(REGULAR, address(n)) for n in range(1, 9)))

    assert results.count("added") == 3
    assert results.count("limit") == 5
    assert len(await limited.list_for_user(REGULAR)) == 3
