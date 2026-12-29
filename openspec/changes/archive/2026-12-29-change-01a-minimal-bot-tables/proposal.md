# Proposal

## Why

The bot cannot store a user or a tracked wallet yet, and the database repo's SQL for these tables is broken. This change defines the three tables of `docs/db-design.md` and proves them on a local, disposable PostgreSQL, so the later database layer (change 02) has something real to build on. There is no live database yet: the VPS database will be rebuilt from these SQL files on `postgres:18`.

## What Changes

- A local test PostgreSQL 18 in Docker, listening only on `127.0.0.1:55432` (`db/docker-compose.test.yml`, project `polypings-test-db`).
- Its credentials in `db/.env` (git-ignored), with `db/.env.example` committed.
- Root `.env.example`: adds `BOT_USERNAME` and `ADMIN_CONTACT` for later features (`config.py` doesn't read them yet) and leaves `DB_USER` and the optional numbers empty.
- `db/init/01_roles.sql`: the bot login (`BOT_DB_USER`) and the `telegram_bot` schema, owned by the user that runs the file. The bot login can read and write rows but cannot create, alter, drop or truncate tables.
- `db/init/02_tables.sql`: `bot_users`, `wallets` and `tracked_wallets`, exactly as in `docs/db-design.md`.
- Database tests in `tests/db/`, skipped when the test database is not running.
- Docs updated to match; `docs/db-contract.md` written.

**Learning mode:** the developer writes every file in `db/` and `tests/`. Claude explains, reviews and writes the docs only.

Out of scope: rebuilding the VPS database, the database repo, any bot code, the alert tables (01b), and running database tests in CI.

## Capabilities

### New Capabilities
- `bot-data-model`: what is stored about users, wallets and who follows which wallet, and what the database itself rejects.
- `database-access`: what the bot's database login may and may not do.
- `test-database`: the local disposable database and how the database tests use it.

### Modified Capabilities
- `app-settings`: what `.env.example` lists.

## Impact

- New: `db/`, `tests/db/`, `docs/db-design.md`, `docs/db-contract.md`.
- Updated docs: `docs/PLAN.md` (01a text, a change 02 task and the old sketches), `.claude/CLAUDE.md` (schema choice, where the SQL lives).
- No new Python dependencies. Developers need Docker and a filled `db/.env` to run the database tests.
