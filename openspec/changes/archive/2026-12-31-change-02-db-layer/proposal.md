# Proposal

## Why

The bot has a schema but no code that talks to it. Changes 03 and 04 need to register users and follow wallets, so one layer must own the connection pool and every SQL statement first.

## What Changes

- One async connection pool per process, built from the settings, opened at startup and closed on shutdown. Startup fails fast with a clear message when the database cannot be reached.
- Store users: insert or update by Telegram ID, refreshing the username.
- Store follows: add (`added`, `duplicate`, `limit`, `label_taken`), remove (`removed`, `not_tracked`) and list a user's wallets. Labels are whitespace-normalised before saving.
- Database tests clean up their own committed rows, and fail instead of skipping in a new CI job.
- `.env.example` sets `DB_PORT=55432` for local development.

Not in this change: address validation and `bad_address` (04), handlers and services (03, 04), the watched-addresses query (moved to 06), trade, outbox and cursor repositories (06, 07), `blocked_at` (03), PgBouncer, migrations, `polymarket_name`.

## Capabilities

### New Capabilities
- `database-connection`: how the bot connects to PostgreSQL at startup and lets go at shutdown.
- `user-wallet-storage`: what happens when users are stored and when they follow, unfollow and list wallets.

### Modified Capabilities
- `app-settings`: a successful startup now needs a reachable database, and no longer prints the settings.
- `test-database`: tests commit and clean up, and must not skip in the CI database job.

## Impact

- New: `src/polypings/db/` (`database.py`, `repositories/users.py`, `repositories/wallets.py`), tests in `tests/db/`.
- Changed: `main.py`, `tests/db/conftest.py`, `.env.example`, `.github/workflows/ci.yml`, `docs/PLAN.md` (change 02 and 06 text).
- Dependencies: none added.
- `uv run python main.py` now needs the database running.
