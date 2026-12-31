import asyncio
import os  
from pathlib import Path

import psycopg
import pytest
import pytest_asyncio
from dotenv import dotenv_values

from polypings.config import load_settings
from polypings.db.database import Database

# The test database's settings: only postgres/.env, never the root .env.
ENV_FILE = Path(__file__).resolve().parents[2] / "postgres" / ".env"
HOST = "127.0.0.1"
PORT = 55432

# Fake values the repository tests use. Only these rows are ever deleted.
TEST_USERS = [9000000001, 9000000002]
TEST_ADDRESS_PREFIX = "0x" + "f" * 32


# psycopg needs the selector event loop, also in tests.
def pytest_asyncio_loop_factories(config, item):
    return {"selector": asyncio.SelectorEventLoop}


def _unavailable(reason: str):
    """Skip the test, or fail it where the database is required (CI)."""
    if os.environ.get("REQUIRE_TEST_DB"):
        pytest.fail(reason)
    pytest.skip(reason)


def _settings() -> dict:
    if not ENV_FILE.exists():
        _unavailable("postgres/.env not found: copy postgres/.env.example and fill it in")  # CHANGED
    return dotenv_values(ENV_FILE)


def _connect(user_key: str, password_key: str) -> psycopg.Connection:
    env = _settings()
    try:
        return psycopg.connect(
            host=HOST,
            port=PORT,
            dbname=env["POSTGRES_DB"],
            user=env[user_key],
            password=env[password_key],
            connect_timeout=2,
            autocommit=True,
        )
    except psycopg.OperationalError as error:
        _unavailable(f"test database not reachable: {error}")  # CHANGED


# Remove anything the repository tests created, and nothing else.
def _delete_test_rows() -> None:
    with _connect("BOT_DB_USER", "BOT_DB_PASSWORD") as conn:
        conn.execute(
            "DELETE FROM telegram_bot.bot_users WHERE telegram_id = ANY(%s)", (TEST_USERS,)
        )
        conn.execute(
            "DELETE FROM telegram_bot.wallets WHERE address LIKE %s", (TEST_ADDRESS_PREFIX + "%",)
        )


@pytest.fixture
def bot_db():
    """A connection as the bot. Everything a test does is rolled back."""
    conn = _connect("BOT_DB_USER", "BOT_DB_PASSWORD")
    with conn:
        with conn.transaction(force_rollback=True):
            yield conn


@pytest.fixture
def owner_db():
    """A connection as the owner, for tests that change structure. Rolled back too."""
    conn = _connect("POSTGRES_USER", "POSTGRES_PASSWORD")
    with conn:
        with conn.transaction(force_rollback=True):
            yield conn


@pytest.fixture
def bot_user() -> str:
    """The bot's username from postgres/.env."""
    return _settings()["BOT_DB_USER"]


@pytest.fixture
def settings():
    """Real Settings for the test database. 9000000001 is a team member."""
    env = _settings()
    return load_settings(
        {
            "BOT_TOKEN": "test-token",
            "TEAM_USER_IDS": "9000000001",
            "DB_HOST": HOST,
            "DB_PORT": str(PORT),
            "DB_NAME": env["POSTGRES_DB"],
            "DB_USER": env["BOT_DB_USER"],
            "DB_PASSWORD": env["BOT_DB_PASSWORD"],
        }
    )


@pytest_asyncio.fixture
async def database(settings):
    """The real Database class, for repository tests. Cleans up before and after."""
    _delete_test_rows()
    db = Database(settings)
    await db.open()
    try:
        yield db
    finally:
        await db.close()
        _delete_test_rows()