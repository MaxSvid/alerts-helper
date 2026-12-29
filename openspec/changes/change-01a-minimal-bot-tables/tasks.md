# Tasks

**Learning mode:** groups 1-4 are written by the developer. Claude does not create or edit files in `db/` or `tests/`; it explains, runs checks and reviews.
After each group: stop, review, the developer commits.

## 1. Container

- [x] 1.1 Write `db/docker-compose.test.yml` (project name `polypings-test-db`, `postgres:18`, credentials as `${...}` from `db/.env`, port `127.0.0.1:55432:5432`, `./init` mounted read-only at `/docker-entrypoint-initdb.d`, `tmpfs` at `/var/lib/postgresql`, a `pg_isready` healthcheck over TCP with `-h 127.0.0.1`) and `db/.env.example`
- [x] 1.2 Check: `docker compose -f db/docker-compose.test.yml up -d --wait` succeeds, `... ps` shows only `127.0.0.1:55432`, then `... down`
- [x] 1.3 Root `.env.example`: add `BOT_USERNAME` and `ADMIN_CONTACT` placeholders, leave `DB_USER` empty (design decision 11; `config.py` doesn't read the two new names yet)

## 2. Roles and schema

- [x] 2.1 Write `db/init/01_roles.sql`: the bot role with `\getenv` and `\gexec`, schema `telegram_bot` owned by `CURRENT_USER`, grants and default privileges as in design decision 1; safe to run twice
- [x] 2.2 Check on a fresh database: no errors in the logs; `\dn+` shows the owner is not the bot; as the bot, `CREATE TABLE telegram_bot.x (i int)` is refused

## 3. Tables

- [x] 3.1 Write `db/init/02_tables.sql`: the three tables, constraints and indexes from `docs/db-design.md`, with `SET search_path = telegram_bot`, named as in design decision 6; safe to run twice
- [x] 3.2 Check on a fresh database: `\d telegram_bot.*` matches the design; running both files again with `psql -v ON_ERROR_STOP=1` gives no error and keeps rows

## 4. Tests

- [x] 4.1 Write `tests/db/conftest.py`: values from `db/.env` only, read with `dotenv_values`; bot and owner connections to `127.0.0.1:55432`; rollback after each test; skip with a reason when `db/.env` is missing or the database is unreachable
- [x] 4.2 Write `tests/db/test_tables.py` for what was not checked by hand: blank or padded labels are rejected with `tracked_wallets_label_format`; one user can follow several wallets without a label. The other `specs/bot-data-model` scenarios were checked by hand in a rolled-back transaction (2026-12-29)
- [x] 4.3 Test that a table created later by the owner gives the bot SELECT, INSERT, UPDATE and DELETE but not TRUNCATE. Row access and refused create, alter, drop and truncate (`specs/database-access`) were checked by hand (task 2.2 and reviews on 2026-12-29)
- [x] 4.4 Running both init files a second time keeps existing rows: no automated test, covered by the manual check in 3.2
- [x] 4.5 Check: `uv run pytest` passes twice with the database up; with it down the database tests are skipped; `uv run ruff check .` and `uv run ruff format --check .` pass

## 5. Close

- [x] 5.1 Write `docs/db-contract.md` (table, column, type, meaning, constraint names, privileges), noting database repo commit `690f684`, that the VPS database will be rebuilt from `db/init/` on `postgres:18`, and the database repo follow-up from `design.md`
- [x] 5.2 Update `docs/PLAN.md` (the `wallets`/`user_wallets` sketches in section 6; the 01a text is done) and `.claude/CLAUDE.md` (schema is `telegram_bot`; the SQL lives in `db/`)
- [x] 5.3 Run `openspec validate change-01a-minimal-bot-tables --strict` and the `code-review` skill
- [ ] 5.4 Archive the change and sync its specs
- [ ] 5.5 Draft the PR text from the template, listing the database repo follow-up under Follow-ups; the developer pushes and opens the PR
