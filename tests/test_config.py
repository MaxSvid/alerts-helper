"""Tests for polypings.config: one test per promise the module makes."""

from pathlib import Path

import pytest

from polypings.config import DEFAULTS, REQUIRED, SettingsError, load_settings

# Fake values for tests only. Nothing here is real or connects anywhere.
VALID = {
    "BOT_TOKEN": "123:secret-token",
    "TEAM_USER_IDS": "111,222",
    "DB_HOST": "db.example.test",
    "DB_PORT": "6543",
    "DB_NAME": "test_db",
    "DB_USER": "test_user",
    "DB_PASSWORD": "secret-password",
}


def test_valid_env_loads_with_defaults():
    settings = load_settings(VALID)
    assert settings.db_port == 6543               # text "6543" became a number
    assert settings.team_user_ids == {111, 222}   # "111,222" became a set of numbers
    assert settings.poll_seconds == 5             # defaults fill in what's not set
    assert settings.max_wallets_per_user == 8
    assert settings.team_max_wallets == 15


def test_all_problems_reported_at_once():
    env = {**VALID, "DB_HOST": "", "POLL_SECONDS": "abc", "TEAM_USER_IDS": "111,,222"}
    with pytest.raises(SettingsError) as error:
        load_settings(env)
    message = str(error.value)
    assert "DB_HOST" in message          # empty counts as missing
    assert "POLL_SECONDS" in message     # not a number
    assert "TEAM_USER_IDS" in message    # bad ID list, all in ONE error


def test_team_members_get_the_team_limit():
    settings = load_settings(VALID)
    assert settings.wallet_limit(111) == 15   # on the team
    assert settings.wallet_limit(999) == 8    # anyone else


def test_secrets_never_printed():
    settings = load_settings(VALID)
    for shown in (repr(settings), str(settings)):
        assert "secret-token" not in shown
        assert "secret-password" not in shown


def test_env_example_lists_every_setting():
    path = Path(__file__).parent.parent / ".env.example"
    names = {
        line.split("=")[0].strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if "=" in line and not line.lstrip().startswith("#")
    }
    assert set(REQUIRED) | set(DEFAULTS) <= names