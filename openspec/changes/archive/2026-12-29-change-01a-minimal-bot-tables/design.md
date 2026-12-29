# Design

## Context

Before this change `db/` and `tests/db/` were empty. `docs/db-design.md` is final for tables, columns and rules. The database repo (commit `690f684`) runs `postgres:18` and creates schema `telegram_bot` for the bot, owned by the bot login; its table SQL (schema `telegram`) does not run. There is no live database: the VPS database will be rebuilt from the SQL files of this change on `postgres:18`. CI has no PostgreSQL.

## Goals / Non-Goals

**Goals:** the three tables with named constraints, a least-privilege bot login, a one-command local database, a few tests for what is not checked by hand (the other rules are checked by hand, see `tasks.md`).

**Non-Goals:** rebuilding the VPS database, changing the database repo, migrations, repositories or other bot code, alert tables, a CI database.

**Who writes what:** the developer writes everything in `db/` and `tests/`. During apply, Claude explains, answers questions, runs checks and reviews, but does not create or edit those files.

## Decisions

1. **Schema `telegram_bot`, owned by whoever runs the init files** (`AUTHORIZATION CURRENT_USER`), never the bot. The bot login gets USAGE on the schema; SELECT, INSERT, UPDATE, DELETE on tables; USAGE, SELECT on sequences; and the same as default privileges. `ALTER DEFAULT PRIVILEGES` has no `FOR ROLE`, so it covers objects created later by the role that ran `01_roles.sql`: run both files, and later table changes, as that same role. No CREATE, no TRUNCATE, no ownership. The bot's `search_path` is `telegram_bot`. Rejected: the database repo's "bot owns the schema", because a leaked bot password could then drop the tables.
2. **The owner is the container's `POSTGRES_USER`.** Both init files then run as that user, so it owns everything without `SET ROLE`. It is a superuser, which is acceptable in a throwaway container. Rejected: a second, non-superuser owner role (more SQL, no extra proof).
3. **Credentials live in `db/.env`** (git-ignored); `db/.env.example` is committed with empty values. The compose file reads them with `${...}`, and `01_roles.sql` reads `BOT_DB_USER` and `BOT_DB_PASSWORD` with `\getenv`. Tests read connection values only from `db/.env`, with `dotenv_values`, so `os.environ` is untouched, and never from the root `.env`. Host and port are fixed to `127.0.0.1:55432` in the tests, so they cannot reach a real database through the tunnel. The test database adds nothing to the root `.env.example` (its only change is decision 11). Rejected: fake passwords written into the compose file, because the same files build the VPS database.
4. **Data on `tmpfs` at `/var/lib/postgresql`** (the PostgreSQL 18 location). `down` then `up` is a fresh database, so init scripts always run again after an edit. Rejected: a named volume, which silently skips changed init scripts. The compose project is `polypings-test-db`.
5. **Scripts can run twice** (PLAN 01a "Done when"): `IF NOT EXISTS` for schema, tables and indexes. `CREATE ROLE` has no `IF NOT EXISTS`, so `01_roles.sql` builds the statement with `format(...) ... WHERE NOT EXISTS` and runs it with `\gexec`. Rejected: a `DO` block, which psql variables do not reach into. A second run does not change an existing role's password or an existing table.
6. **Constraint names** (the later error mapping relies on them):

   | Table | Names |
   |---|---|
   | `bot_users` | `bot_users_pkey`, `bot_users_telegram_id_positive`, `bot_users_username_length` |
   | `wallets` | `wallets_pkey`, `wallets_address_unique`, `wallets_address_format`, `wallets_polymarket_name_length` |
   | `tracked_wallets` | `tracked_wallets_pkey`, `tracked_wallets_user_fk`, `tracked_wallets_wallet_fk`, `tracked_wallets_label_format`, `tracked_wallets_label_unique` (unique index), `tracked_wallets_wallet_id_idx` (plain index) |

   "Every constraint is named" is read as PK, FK, unique and CHECK; `NOT NULL` keeps its automatic name. `02_tables.sql` uses `SET search_path = telegram_bot` instead of qualified names; if the schema is missing, the create fails rather than landing in `public`.
7. **One label uniqueness rule:** the unique index `tracked_wallets_label_unique` on `(telegram_id, lower(label))`. It rejects exact and case-only duplicates alike, so both report the same name. Rejected: an extra plain `UNIQUE (telegram_id, label)`, which adds nothing and could report a second name.
8. **Tabs and line breaks in labels are the bot's job.** The database keeps the simple rule `label = btrim(label)` with 1-64 characters, so the SQL stays readable for the team; `btrim` strips only spaces. Change 02 normalises labels with `" ".join(label.split())`, which turns any whitespace into single spaces; an empty result is stored as NULL. Accepted: a write that bypasses the bot can store a tab or a line break. Rejected: a regular expression in the check.
9. **Two names per wallet.** `wallets.polymarket_name` is the public Polymarket profile name, the same for every follower (nullable, 1-100 characters). `tracked_wallets.label` is the user's own name for it. Nothing fills `polymarket_name` yet.
10. **Tests** use plain synchronous `psycopg` (already installed). Each test runs in a transaction that is rolled back, which needs no TRUNCATE. One fixture connects as the bot, one as the owner (future-table test only). A short connect timeout decides the skip.
11. **Root `.env.example`** also lists `BOT_USERNAME` and `ADMIN_CONTACT`, with placeholders, for later features. `config.py` does not read either yet; whichever change first needs one adds it. `DB_USER` is left empty, and so are the optional numbers, which fall back to their defaults. This changes the `app-settings` requirement (spec delta in this change).

## Risks / Trade-offs

- [CI skips the database tests, so a broken table file can be merged] → run them locally before the PR and say so in it; adding a PostgreSQL service to `.github/` needs Max's agreement and is a follow-up.
- [The schema owner differs from the database repo, where the bot owns `telegram_bot`] → record it in `docs/db-contract.md` as something to change when the database repo takes these files.
- [`DB_USER` is empty in the example, so a new developer has to know the login] → it is `usr_telegram_bot`; `docs/PLAN.md` and `.claude/CLAUDE.md` say so.
- [There is no live database to compare with] → `docs/db-contract.md` describes what these files build, which is what the VPS database will be rebuilt from.
- [`IF NOT EXISTS` hides later edits to a table that already exists] → harmless for the test container and the rebuild; changes after the VPS holds data need migrations.

## Follow-ups

- **Database repo:** rebuild the VPS database on `postgres:18` from `db/init/`, run as one admin role that owns schema `telegram_bot`, with `BOT_DB_USER=usr_telegram_bot` and `BOT_DB_PASSWORD` passed to the container. Done in that repo, not in this change.
- **Change 02:** normalise labels (decision 8).
