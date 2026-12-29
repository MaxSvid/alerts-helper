from pathlib import Path

import psycopg
import pytest
from dotenv import dotenv_values

# The test database's settings: only db/.env, never the root .env.
ENV_FILE = Path(__file__).resolve().parents[2] / "db" / ".env"
HOST = "127.0.0.1"
PORT = 55432


def _settings() -> dict:
    if not ENV_FILE.exists():
        pytest.skip("db/.env not found: copy db/.env.example and fill it in")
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
        pytest.skip(f"test database not reachable: {error}")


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
    """The bot's username from db/.env."""
    return _settings()["BOT_DB_USER"]
