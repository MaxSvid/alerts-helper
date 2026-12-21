# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Project plan: see docs/PLAN.md. The project is called **PolyPings** (project name `polypings`, package `src/polypings/`, import `polypings`). Database-side names keep their old names (`kairos-database`, `alpha1_vps_network`, `usr_telegram_bot`, the PostgreSQL-server repo).

A Telegram bot (aiogram 3) that polls the Polymarket Data API v2 for trades by tracked wallets and sends alerts to any user (the bot is open to everyone). It stores its state in PostgreSQL and connects to it directly (PgBouncer comes later). The database comes from a **separate** repo.

- **Workflow:** one OpenSpec change at a time, in the PLAN.md section 10 order. The steps are propose, apply, check the change's "Done when", then archive. Don't start a change whose dependencies aren't archived.
- **PROBE facts:** PLAN.md section 3 marks some facts as PROBE (unconfirmed). If reality differs, update PLAN.md first, then the code.

## Architecture & Patterns

The bot is one process with one asyncio loop, wired together in `app.py` (`Application`). It runs three long-running tasks that share one connection pool:
1. **aiogram polling:** handlers call services, services call repositories.
2. **`WalletMonitor`:** polls each watched wallet through a `TradeSource` interface. Today that's `ActivityTradeSource`; an on-chain source may be added later. It stores each trade and advances a per-wallet cursor.
3. **`OutboxDispatcher`:** claims rows from `alert_outbox` and sends them to Telegram.

Rules that span several files:
- **One statement for a trade and its alerts.** Storing a trade and queueing its alerts happen in one SQL statement: an `INSERT ... ON CONFLICT DO NOTHING RETURNING` CTE feeds the `alert_outbox` insert. A replayed trade queues 0 alerts.
- **At-least-once delivery.** The dispatcher claims rows with `FOR UPDATE SKIP LOCKED` and reclaims rows stuck in `sending`. A rare duplicate after a crash is accepted.
- **Cursors never move backwards.** A newly tracked wallet starts with cursor = now, so its history is never replayed. Each poll re-reads a 30 s overlap, and database dedupe absorbs the repeats.
- **Layering.** Handlers contain no SQL, and repositories never call Telegram. A handler parses the command, calls one service method and sends one reply. Services return result codes (`added`, `duplicate`, `limit`, `bad_address`, `removed`, `not_tracked`), and the handler maps each code to text.
- **Classes vs functions.** Use classes only for things with a lifecycle or state: `Database`, `PolymarketClient`, the monitor, the dispatcher, repositories. Formatting and parsing are plain functions (`bot/formatters.py`).

## Stack Best Practices

- **psycopg 3, direct connection to PostgreSQL:**
  - Create one `AsyncConnectionPool` per process with `open=False` and `dict_row`, and at most 8–10 connections.
  - PgBouncer comes later; when it's added, set `prepare_threshold=None` and switch `DB_PORT` to 6432.
  - Use fully qualified `<schema>.<table>` names in SQL.
- **Polymarket Data API v2** (checked against the docs and `/v2/openapi.json` on 2026-12-15):
  - **Base URL:** `https://data-api.polymarket.com/v2`, no auth. v1 was retired on 2026-11-02.
  - **Pagination:** cursor only. Responses look like `{data, pagination: {limit, offset, has_more, next_cursor}}`. Follow `next_cursor` until it is `null`, and resend identical filters on every page.
  - **`/v2/activity`:** filter with `type=TRADE` and pass `sort_direction=ASC`, because the default is `DESC`. `start`/`end` are epoch seconds.
  - **`/v2/trades`:** `taker_only` defaults to `true`. Pass `false` to include trades where the wallet was the maker. Whether `/v2/activity` includes maker trades is still a PROBE.
  - **`user` parameter:** takes the **proxy wallet** address, which responses call `proxy_wallet`.
  - **Rate limits:** per IP, over sliding 10 s windows: 200 for `/activity`, 200 for `/positions`, 300 for `/trades`, 800 across all of v2.
  - **Errors:** `429` and `503 request_timeout` carry `Retry-After` in seconds. Back off with jitter on 5xx and network errors, and log the `x-trace-id` header.
  - The delay between a trade and its appearance in the API is not documented (PROBE). `/v2/status` reports how far the data lags behind the chain.
- **Telegram:** use HTML parse mode, and run `html.escape()` on every market title and user label.

## Anti-Patterns

- Splitting the trade insert and the alert fan-out into two statements, or doing "select, then insert" instead of `ON CONFLICT`.
- Using `LISTEN/NOTIFY`, which PgBouncer transaction mode (planned for later) won't support.
- Passing `options=-c search_path=...` in the connection string, which PgBouncer (planned for later) rejects.
- Sending `offset` to the v2 API, which returns HTTP 400, or changing filters partway through a cursor walk.
- Hard-coding the wallet limit. For now the limit comes from
  `Settings.wallet_limit(telegram_id)`: `TEAM_MAX_WALLETS` (default 15) for
  `TEAM_USER_IDS`, `MAX_WALLETS_PER_USER` (default 8) for everyone else. Check the
  count and insert in ONE transaction after locking the user row
  (`SELECT ... FOR UPDATE`) so parallel taps can't exceed it. The tiers
  table and a DB trigger replace this later (PLAN.md D6).
- Inventing column names. Take them from `docs/db-contract.md`; the SQL in PLAN.md section 6 is only a sketch.
- Writing schema SQL in this repo. It belongs in the database repo.

## Data Models

**Database repo:** `D:\PostgreSQL server` (GitHub `MaxSvid/PostgreSQL-server`), checked at commit `690f684`. Read it, but don't edit it from here. The schema lives in `database/init/*.sql`, and no migrations exist yet. It **differs from PLAN.md**:
- **Schemas:**
  - The tables are in schema `telegram`, which has no owner and grants the bot nothing.
  - A second schema, `telegram_bot`, is owned by the bot login and is its default search path.
  - Which schema the bot uses is undecided.
- **`tiers(tier TEXT PK, max_wallets)`:** rows `standard`=5 and `team`=12. There is no `user` tier. The bot does not use this table for now (limits come from `Settings.wallet_limit()`).
- **`bot_users` and `wallets`:** the SQL is broken.
  - `bot_users` has two primary keys and no Telegram-ID column.
  - In `wallets`, `address` and `label` have no types.
- **No shared wallet list:** `wallets` holds one row per user (`user_id` FK). There is no `user_wallets` table and no `watched_wallets` view.
- **Planned alert tables** (change 01, not created yet): `trade_events`, `alert_outbox`, `wallet_cursors`, and a `v_user_wallets` view. Draft SQL is in PLAN.md section 6.
- **Wallet addresses** are stored as `0x` + 40 lowercase hex.

**Polymarket `/v2/activity` items:** `proxy_wallet`, `timestamp`, `condition_id`, `type`, `size`, `usdc_size`, `transaction_hash`, `price`, `token_id`, `side`, `outcome_index`, `title`, `slug`, `event_slug`, `outcome`.

**Polymarket `/v2/positions` items:** `current_size`, `avg_price`, `current_price`, `current_value`, `total_cost_usdc`, `unrealized_pnl`, `title`, `outcome`, `redeemable`, `mergeable`. `status` defaults to `OPEN`, and the sort defaults to `CURRENT_VALUE`.

`docs/db-contract.md` (change 01) can't be written until the database repo is fixed.

## Security & Configuration

- **Secrets:** settings come from `.env`, which is never committed (it is git-ignored: `git check-ignore -v .env` names the rule, and `git ls-files` must never list it). `.env.example` holds empty values or placeholders. Never use `git add -f`.
- **Wallet limit:** `TEAM_MAX_WALLETS` (default 15) for team members, `MAX_WALLETS_PER_USER` (default 8) for everyone else, both in `.env` and free; read through `Settings.wallet_limit()`. Tiers and paid subscriptions come after the MVP.
- **Access:** open to everyone, no whitelist and no rejection message. `TEAM_USER_IDS` (the owner and 3 teammates) only decides the higher wallet limit. `/start` registers any user and shows a short privacy note.
- **Database login:** **`usr_telegram_bot`**, not the `app_telegram_bot` that the old access doc names (PLAN.md only quotes it). The roles `grp_owner` and `grp_telegram_write` don't exist, and the login has no connection limit set.
- **Connection:**
  - Locally: SSH tunnel to the VPS, `DB_HOST=127.0.0.1`, `DB_PORT=15432` (`.env.example` keeps 5432 as the generic default).
  - In Docker on the VPS: join network **`alpha1_vps_network`** and use `DB_HOST=dev1_postgres`, `DB_PORT=5432`. (PgBouncer is `dev1_pgbouncer:5432` inside the network; 6432 is only its host-published port.)
- **Database repo bugs to fix before change 01:**
  - Init scripts `01` and `04` hard-code database `my_database`, but `.env.example` uses `appdb`.
  - `04` has invalid `PASSWORD:` syntax.
  - `pgbouncer.ini`'s `auth_query` calls `public.pgbouncer_auth_lookup`, but the function created is `pgbouncer.get_auth`.
  - The password variable `APP_TELEGRAM_BOT_PASSWORD` is never passed to the container.
  - The `proxies` table lands in `public`.
- **`pyproject.toml`:** no build-system yet, which the `src/` layout needs (change 00). Dependencies were installed with `uv add` (aiogram, psycopg[binary,pool], httpx, python-dotenv; dev: pytest, pytest-asyncio).

## Commands & Scripts

Windows PowerShell, Python 3.13 managed with uv:

```powershell
uv sync                                               # install dependencies
uv run python main.py                                 # run the bot
uv run pytest                                         # all tests
uv run pytest tests\db                                # DB tests (need a scratch database)
uv run pytest tests\path\test_x.py::test_name         # single test
uv run pytest -k "outbox and not slow"                # tests by name
uv run python scripts\probe_api.py 0xWALLET           # Polymarket API probe (change 05)
ssh -N -L 15432:127.0.0.1:5432 <vps-host>             # tunnel to the VPS PostgreSQL (keep open)
git -C "D:\PostgreSQL server" rev-parse --short HEAD  # database commit to note in db-contract.md
```

The pytest and probe commands will work once change 00 has created `tests\` and `scripts\`.

### CI
- Every PR runs `uv run ruff check .`, `uv run ruff format --check .` and `uv run pytest` (`.github/workflows/ci.yml`). Run all three before saying a task group is done.
- Ruff skips `.claude`, `openspec` and `docs` (see `pyproject.toml`).
- Don't change `.github/`, the Ruff config or the pytest config without asking Max or team member first.

### Commit policy
- Claude MAY commit only: `openspec/**` and `.claude/**`.
- Claude MUST NOT commit (or `git add`) anything else: `src/`, `tests/`, `scripts/`, `main.py`, `pyproject.toml`, `uv.lock`, `.gitignore`, `.env.example`, `docs/`.
- After finishing a task group, stop and tell Max which files changed and suggest a commit message. Max reviews the diff and commits himself.
- Never mix code and openspec/.claude files in one commit.
- Never push. Max pushes.

### Working with Max
- Max is learning as we build. After each task group (and after any code change), explain the new code step by step: what each part does, why it's designed that way, and which alternative was rejected and why. Use plain language and short code excerpts.
- Then give Max one small exercise to try before he commits (for example: change one value and predict what a test will do, or write one extra assert). Keep it under 5 minutes, and say how to undo it (`git restore <file>`).
- Don't move on to the next task group until Max says he has committed.

## Skills: use ONLY when I name them in the task
- pydantic-models-py: settings class and Polymarket API models
- postgresql: schema design (database repo work only; docs/PLAN.md and
  docs/db-contract.md win over it)
- code-review: run at the end of every change
- code-explainer: after each change, explain the new code to me in detail
Skills in .claude/skills-parked are off limits.

## Working with me
- I am a university student learning from this project. For every file you
  create, explain what it does and why, in plain language, before moving on.
- Never read, print or commit `.env`.