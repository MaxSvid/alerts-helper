import pytest

from polypings.db.repositories.users import UserRepository

pytestmark = pytest.mark.asyncio

USER = 9000000001


async def usernames_for(database, telegram_id):
    async with database.connection() as conn:
        cursor = await conn.execute(
            "SELECT username FROM telegram_bot.bot_users WHERE telegram_id = %s", (telegram_id,)
        )
        return [row["username"] for row in await cursor.fetchall()]


async def test_new_user_is_stored(database):
    await UserRepository(database).upsert(USER, "tester")

    assert await usernames_for(database, USER) == ["tester"]


async def test_saving_again_updates_the_same_row(database):
    users = UserRepository(database)

    await users.upsert(USER, "old_name")
    await users.upsert(USER, "new_name")
    assert await usernames_for(database, USER) == ["new_name"]

    await users.upsert(USER, None)
    assert await usernames_for(database, USER) == [None]
