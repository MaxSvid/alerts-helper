import asyncio
import logging
import sys

from dotenv import load_dotenv
from psycopg_pool import PoolTimeout

from polypings.config import Settings, SettingsError, load_settings
from polypings.db.database import Database
from polypings.logging_setup import setup_logging

log = logging.getLogger(__name__)


async def run(settings: Settings) -> int:
    db = Database(settings)
    try:
        await db.open()
        log.info("connected to the database at %s:%s", settings.db_host, settings.db_port)
        return 0
    except PoolTimeout:
        print(
            f"Could not connect to the database at {settings.db_host}:{settings.db_port}",
            file=sys.stderr,
        )
        return 1
    finally:
        await db.close()


def main() -> int:
    load_dotenv()  # real environment variables win over .env
    setup_logging()
    try:
        settings = load_settings()
    except SettingsError as e:
        print(e)
        return 1

    # psycopg needs a selector event loop (Windows uses a different one by default)
    return asyncio.run(run(settings), loop_factory=asyncio.SelectorEventLoop)


if __name__ == "__main__":
    sys.exit(main())
