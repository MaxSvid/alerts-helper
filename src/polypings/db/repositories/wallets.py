from psycopg.errors import UniqueViolation

from polypings.config import Settings
from polypings.db.database import Database


def normalize_label(label: str | None) -> str | None:
    """Turn any whitespace into single spaces; a blank label becomes None."""
    if label is None:
        return None
    return " ".join(label.split()) or None


class WalletRepository:
    """Adds and removes the wallets a user tracks."""

    def __init__(self, database: Database, settings: Settings) -> None:
        self._database = database
        self._settings = settings

    async def add(self, telegram_id: int, address: str, label: str | None = None) -> str:
        """Track a wallet. Returns added, duplicate, limit or label_taken."""
        label = normalize_label(label)
        try:
            async with self._database.connection() as conn, conn.transaction():
                # 1. Lock the user, so two adds for the same user run one after the other.
                cursor = await conn.execute(
                    "SELECT 1 FROM telegram_bot.bot_users WHERE telegram_id = %s FOR UPDATE",
                    (telegram_id,),
                )
                if await cursor.fetchone() is None:
                    raise ValueError(f"unknown user {telegram_id}")

                # 2. Already tracked?
                cursor = await conn.execute(
                    """
                    SELECT 1
                    FROM telegram_bot.tracked_wallets t
                    JOIN telegram_bot.wallets w ON w.id = t.wallet_id
                    WHERE t.telegram_id = %s AND w.address = %s
                    """,
                    (telegram_id, address),
                )
                if await cursor.fetchone() is not None:
                    return "duplicate"

                # 3. At the limit?
                cursor = await conn.execute(
                    "SELECT count(*) AS n FROM telegram_bot.tracked_wallets WHERE telegram_id = %s",
                    (telegram_id,),
                )
                row = await cursor.fetchone()
                if row["n"] >= self._settings.wallet_limit(telegram_id):
                    return "limit"

                # 4. Store the wallet once (another user may have it already), then get its id.
                await conn.execute(
                    """
                    INSERT INTO telegram_bot.wallets (address) VALUES (%s)
                    ON CONFLICT (address) DO NOTHING
                    """,
                    (address,),
                )
                cursor = await conn.execute(
                    "SELECT id FROM telegram_bot.wallets WHERE address = %s", (address,)
                )
                wallet = await cursor.fetchone()

                # 5. Track it.
                await conn.execute(
                    """
                    INSERT INTO telegram_bot.tracked_wallets (telegram_id, wallet_id, label)
                    VALUES (%s, %s, %s)
                    """,
                    (telegram_id, wallet["id"], label),
                )
        except UniqueViolation as error:
            if error.diag.constraint_name != "tracked_wallets_label_unique":
                raise
            return "label_taken"
        return "added"

    async def remove(self, telegram_id: int, address: str) -> str:
        """Stop tracking a wallet. Returns removed or not_tracked."""
        async with self._database.connection() as conn:
            cursor = await conn.execute(
                """
                DELETE FROM telegram_bot.tracked_wallets t
                USING telegram_bot.wallets w
                WHERE w.id = t.wallet_id AND t.telegram_id = %s AND w.address = %s
                """,
                (telegram_id, address),
            )
            return "removed" if cursor.rowcount else "not_tracked"

    async def list_for_user(self, telegram_id: int) -> list[dict]:
        """The wallets a user tracks, oldest first."""
        async with self._database.connection() as conn:
            cursor = await conn.execute(
                """
                SELECT w.address, t.label
                FROM telegram_bot.tracked_wallets t
                JOIN telegram_bot.wallets w ON w.id = t.wallet_id
                WHERE t.telegram_id = %s
                ORDER BY t.created_at, t.wallet_id
                """,
                (telegram_id,),
            )
            return await cursor.fetchall()
