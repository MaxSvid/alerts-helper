from polypings.db.database import Database


class UserRepository:
    """Saves and updates Telegram users."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def upsert(self, telegram_id: int, username: str | None) -> None:
        async with self._database.connection() as conn:
            await conn.execute(
                """
                INSERT INTO telegram_bot.bot_users (telegram_id, username)
                VALUES (%s, %s)
                ON CONFLICT (telegram_id) DO UPDATE SET username = EXCLUDED.username
                """,
                (telegram_id, username),
            )
