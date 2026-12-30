from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from polypings.config import Settings


class Database:
    """Owns the bot's connection pool: opened once at start, closed once at the end."""

    def __init__(self, settings: Settings) -> None:
        self._pool = AsyncConnectionPool(
            kwargs={
                "host": settings.db_host,
                "port": settings.db_port,
                "dbname": settings.db_name,
                "user": settings.db_user,
                "password": settings.db_password,
                "row_factory": dict_row,
            },
            min_size=1,
            max_size=8,
            open=False,
        )

    async def open(self) -> None:
        await self._pool.open(wait=True, timeout=10)

    async def close(self) -> None:
        await self._pool.close()

    def connection(self):
        return self._pool.connection()
