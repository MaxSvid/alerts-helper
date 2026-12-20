import os
from dataclasses import dataclass, field

# Settings that MUST be set. An empty value counts as missing.
REQUIRED = ("BOT_TOKEN", "TEAM_USER_IDS", "DB_HOST", "DB_PORT",
            "DB_NAME", "DB_USER", "DB_PASSWORD")

DEFAULTS = {
    "POLL_SECONDS": "5", "MAX_WALLETS_PER_USER": "8",   
    "TEAM_MAX_WALLETS": "15", "PM_BASE_URL": "https://data-api.polymarket.com/v2",
}


class SettingsError(Exception):
    """Configuration is missing or invalid; the message says what to fix."""


@dataclass(frozen=True)  # frozen: no code can change a setting while the bot runs
class Settings:
    bot_token: str = field(repr=False)     # secret: never shown by print() or logs
    team_user_ids: frozenset[int]
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str = field(repr=False)   # secret
    poll_seconds: int
    pm_base_url: str
    max_wallets_per_user: int
    team_max_wallets: int

    def wallet_limit(self, telegram_id: int) -> int:
        """How many wallets this Telegram user may track."""
        if telegram_id in self.team_user_ids:
            return self.team_max_wallets
        return self.max_wallets_per_user


def load_settings(environ=os.environ) -> Settings:
    """Build Settings from a dict-like object (tests pass a dict; main.py passes os.environ)."""
    problems: list[str] = []

    # 1. Required settings must be present.
    missing = [name for name in REQUIRED if not _read(environ, name)]
    if missing:
        problems.append("Missing required settings: " + ", ".join(missing))

    # 2. Turn text into numbers. Bad values are added to `problems`.
    team_user_ids = _to_id_set(environ, "TEAM_USER_IDS", problems)
    db_port = _to_int(environ, "DB_PORT", problems)
    poll_seconds = _to_int(environ, "POLL_SECONDS", problems)
    max_wallets = _to_int(environ, "MAX_WALLETS_PER_USER", problems)
    team_max_wallets = _to_int(environ, "TEAM_MAX_WALLETS", problems)

    # 3. Stop here with one error that lists everything wrong.
    if problems:
        raise SettingsError("; ".join(problems))

    # 4. Everything is valid: build the read-only settings.
    return Settings(
        bot_token=_read(environ, "BOT_TOKEN"),
        team_user_ids=team_user_ids,
        db_host=_read(environ, "DB_HOST"),
        db_port=db_port,
        db_name=_read(environ, "DB_NAME"),
        db_user=_read(environ, "DB_USER"),
        db_password=_read(environ, "DB_PASSWORD"),
        poll_seconds=poll_seconds,
        pm_base_url=_read(environ, "PM_BASE_URL"),
        max_wallets_per_user=max_wallets,
        team_max_wallets=team_max_wallets,
    )


def _read(environ, name: str) -> str:
    """The value as text without surrounding spaces, else its default, else ""."""
    return (environ.get(name) or "").strip() or DEFAULTS.get(name, "")


def _to_int(environ, name: str, problems: list[str]) -> int:
    """The value as a whole number. A bad value is added to `problems`."""
    text = _read(environ, name)
    if not text:
        return 0  # missing: already reported in step 1
    try:
        return int(text)
    except ValueError:
        problems.append(f"{name} must be a whole number, got {text!r}")
        return 0  # never used: load_settings raises before building Settings


def _to_id_set(environ, name: str, problems: list[str]) -> frozenset[int]:
    """A comma-separated list of Telegram IDs, e.g. "111,222"."""
    text = _read(environ, name)
    if not text:
        return frozenset()  # missing: already reported in step 1
    try:
        return frozenset(int(part) for part in text.split(","))
    except ValueError:
        problems.append(f"{name} must be comma-separated whole numbers, got {text!r}")
        return frozenset()