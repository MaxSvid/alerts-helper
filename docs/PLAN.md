# PolyPings Bot: Build Plan (for OpenSpec)

Telegram bot that watches Polymarket wallets and sends each tracked wallet's new trades to the users who track it, using aiogram 3, psycopg 3 (async pool), the Polymarket Data API v2 and the existing, **separate** `kairos-database` (PostgreSQL; the bot connects directly for now, PgBouncer comes later). The database repo is not linked to the bot repo yet; it can be added as a git submodule once PostgreSQL is finished (change 13).

## 0. How to use this file

1. Work **one change at a time**, in order (section 7).
2. For each change: paste its **Proposal prompt** into `/openspec-propose`, review the generated tasks, run `/openspec-apply-change`, test against the **Done when** line, then `/openspec-archive-change`. Each change gets its own git branch (`change-NN-<topic>`), merged to `main` through a PR.
3. Never start a change whose dependencies are not archived.
4. If a fact marked **PROBE** turns out different from this plan, fix the plan first, then the code. A plan that disagrees with reality is worse than none.

---

## 1. Scope

**MVP (v1.0):**
- Open access: any Telegram user can use the bot (no whitelist). `TEAM_USER_IDS` (the owner and 3 teammates) only decides the higher wallet limit.
- `/track <address> [label]`, `/untrack <address>`, `/list`.
- Every new trade by a tracked wallet is sent to everyone who tracks that wallet, within seconds to a few tens of seconds.
- `/positions` shows a wallet's open positions with market names.
- `/notifymode full|compact`, `/plan`.
- Limits, free for now: team members track up to **15** wallets (`TEAM_MAX_WALLETS`), everyone else up to **8** (`MAX_WALLETS_PER_USER`); both come from `.env`. Tiers (public, team, paid) stored in the database, and paid subscriptions, come later, after the MVP.
- You can see in the database which username tracks which wallet.
- Runs 24/7 in Docker on the VPS, talking directly to PostgreSQL (PgBouncer comes later).

**Not in MVP:** wallet tiers (public / team / paid) and the database trigger that enforces them, subscriptions and payments (section 7 change 14), PgBouncer, the database submodule (change 13), historical backfill and PnL, wallet scoring, Hyperliquid, web dashboard, on-chain listener (kept as an optional later change, section 7 change 12).

---

## 2. Decisions and the reasoning behind them

| # | Decision | Why |
|---|---|---|
| D1 | **Detect trades by polling the Data API v2** (`/v2/activity`) behind a `TradeSource` interface | It is the API you asked to use, needs no RPC provider, and is far simpler. The on-chain listener decided earlier needs the V2 exchange ABI and addresses, which I could not confirm. The interface lets you add the on-chain source later without touching the rest. Trade-off: latency equals your poll interval (default 5 s per cycle), and rate limits are unknown (PROBE). |
| D2 | **Database stays a separate repo for now; no submodule yet** | You are still building PostgreSQL, so its files change often, and a submodule would add a two-commit routine on every change. The bot only needs the database at runtime (a direct connection for now, PgBouncer later), not its files. The bot's knowledge of the tables lives in `docs/db-contract.md`, copied by hand from the database repo. When PostgreSQL is finished, add the submodule (change 13) to pin the schema version. |
| D3 | **One database login (`usr_telegram_bot`) for the whole bot process** | The database repo defines this login (your access doc calls it `app_telegram_bot`). Splitting the bot and the detector into two logins is possible later but is premature complexity for one process. |
| D4 | **Outbox table for alerts**: detector writes "send X to user Y", dispatcher sends | A crash between "trade seen" and "message sent" loses nothing. At-least-once delivery (a rare duplicate after a crash is accepted). `LISTEN/NOTIFY` is avoided because PgBouncer transaction mode (planned for later) will not support it. The bot connects directly to PostgreSQL for now. |
| D5 | **Open access; `TEAM_USER_IDS` only decides the higher limit** | The bot is for everyone, so no whitelist and no rejection message. The team list (the owner and 3 teammates) is read from `.env` and only affects the wallet limit. |
| D6 | **Limits come from `Settings.wallet_limit(telegram_id)`**: `TEAM_MAX_WALLETS` (default 15) for team members, `MAX_WALLETS_PER_USER` (default 8) for everyone else; later a tiers table (public, team, paid) replaces it | Free for now, so a config value is enough. The limit is checked in the same transaction as the insert, after locking the user row, so two quick taps cannot exceed it. When tiers arrive, the `tiers` table and a database trigger replace this check, so no future script can bypass it. |
| D7 | **OOP only where something has a lifecycle or state**: `Database`, `PolymarketClient`, `WalletMonitor`, `OutboxDispatcher`, `Application`, repositories. Formatting and parsing stay plain functions | You asked for async OOP with one file per task. Classes that wrap nothing add noise. |
| D8 | **Telegram messages use HTML parse mode with `html.escape()` on every market title and label** | Market titles contain `<`, `&` and similar; unescaped, Telegram rejects the message. |

---

## 3. What is verified and what is not

Verified by reading the Polymarket docs today:

- Base URL `https://data-api.polymarket.com/v2`, all `GET`, no auth.
- Wallet parameter is **`user`**.
- Pagination is **cursor only**: follow `pagination.next_cursor` until `null`. Sending `offset` returns HTTP 400. Resend the same filters on every page.
- `/v2/activity` params: `user`, `limit` (max 1000), `cursor`, `type`, `side`, `start`/`end` (epoch seconds), `sort_direction` (`ASC`/`DESC`).
- `/v2/activity` item fields: `proxy_wallet`, `timestamp`, `condition_id`, `type`, `size`, `usdc_size`, `transaction_hash`, `price`, `token_id`, `side`, `outcome_index`, `title`, `slug`, `event_slug`, `outcome`.
- `/v2/trades` params: `user`, `limit` (max 1000), `cursor`, `side`, `start`/`end` (only with `user`), **`taker_only` defaults to `true`**.
- `/v2/positions`: wallet param `user`, `status` defaults to `OPEN`, `start`/`end` filter on `last_event_at`. Rows contain shares, average and current price, cost, current value, PnL, `redeemable`, `mergeable`.
- Errors: HTTP `429` with `Retry-After`, `503 request_timeout`.
- Exchange contracts on Polygon (only needed if you later add the on-chain source): CTF Exchange `0xE111180000d2663C0091e4f400237545B87B996B`, Neg Risk CTF Exchange `0xe2222d279d744050d28e00520010520000310F59`, Poly v2 Exchange proxy `0xe3333700cA9d93003F00f0F71f8515005F6c00Aa`.

**PROBE (not confirmed; change 05 starts with a probe script):**

| Question | Why it matters |
|---|---|
| Is the activity `type` for trades literally `TRADE`? | The detector filters on it. |
| Does `/v2/activity` return trades where the wallet was the **maker**, or only taker fills? | Missing maker fills would mean missed alerts. If not covered, use `/v2/trades?taker_only=false`. |
| Does `user=` accept the profile (EOA) address, or only the proxy wallet? | Decides how `/track` resolves addresses. Store the `proxy_wallet` the API returns. |
| Exact field names of `/v2/trades` and `/v2/positions` items | The docs page I could read was truncated. |
| Rate limits (requests per second) | Sets the poll interval and concurrency. |
| Delay between a trade on Polymarket and its appearance in the API | Sets the real "at the moment" latency. |
| The real schema, columns and login. The database repo (commit `690f684`) has schemas `telegram` and `telegram_bot`, login `usr_telegram_bot`, tiers `standard`=5 / `team`=12 and one `wallets` row per user; the access doc says `app_telegram_bot`, `user_wallets` and `grp_*` roles | Run the three read-only queries on the live database to learn which is true before writing `docs/db-contract.md` (change 01a). |

Two older notes are now outdated by the v2 API: `/activity` no longer has the ~5,500-row offset cap (it uses cursors and `start`/`end`), and `/positions` now has `start`/`end`. Verify during the probe.

---

## 4. Architecture

```mermaid
flowchart LR
    PM["Polymarket Data API v2"] -->|poll every N s| MON["WalletMonitor<br/>(detector)"]
    MON -->|insert trade + fan-out in ONE statement| DB[("PostgreSQL<br/>schema telegram")]
    DB -->|claim pending rows| DISP["OutboxDispatcher"]
    DISP -->|send_message| TG["Telegram"]
    USER["Team member"] -->|/track /list /positions| BOT["aiogram handlers"]
    BOT --> SVC["Services"] --> DB
    BOT -->|/positions| PM
    DB -.-> PGB["PgBouncer :6432<br/>(later)"]
```

One Python process, one asyncio event loop, three long-running tasks: aiogram polling, `WalletMonitor`, `OutboxDispatcher`. They share one connection pool.

---

## 5. Folder layout

Your project root: `D:\PolyPing Core Projects\PolyPing Bot Alerts`. The package is `polypings`. Each change creates the folders it needs.

```
PolyPing Bot Alerts/
├─ openspec/                     ← created by `openspec init`
├─ docs/
│   └─ db-contract.md            ← real tables/columns, copied by hand from the separate database repo (change 01)
├─ scripts/
│   └─ probe_api.py              ← one-off API probe (change 05)
├─ src/polypings/
│   ├─ config.py                 ← Settings: reads .env, validates, one object
│   ├─ logging_setup.py
│   ├─ app.py                    ← Application: builds everything, starts and stops it
│   ├─ db/
│   │   ├─ database.py           ← Database: owns the AsyncConnectionPool
│   │   └─ repositories/
│   │       ├─ users.py          ← UserRepository
│   │       ├─ wallets.py        ← WalletRepository
│   │       ├─ trades.py         ← TradeRepository (store + fan-out)
│   │       ├─ outbox.py         ← OutboxRepository (claim, mark sent/failed, reclaim)
│   │       └─ cursors.py        ← CursorRepository (last seen trade time per wallet)
│   ├─ polymarket/
│   │   ├─ client.py             ← PolymarketClient (httpx, retries, 429 handling)
│   │   ├─ models.py             ← Trade, Position dataclasses + from_api()
│   │   ├─ source.py             ← TradeSource (abstract base class)
│   │   └─ activity_source.py    ← ActivityTradeSource(TradeSource)
│   ├─ services/
│   │   ├─ wallet_service.py     ← track / untrack rules, address normalising, limit messages
│   │   ├─ wallet_monitor.py     ← WalletMonitor: the detector loop
│   │   ├─ outbox_dispatcher.py  ← OutboxDispatcher: sends alerts
│   │   └─ positions_service.py  ← fetch + cache positions
│   └─ bot/
│       ├─ factory.py            ← builds Bot and Dispatcher, registers routers
│       ├─ handlers/ start.py wallets.py positions.py settings.py
│       ├─ keyboards.py
│       └─ formatters.py         ← format_alert, format_positions (plain functions)
├─ tests/
├─ main.py                       ← asyncio.run(Application().run())
├─ .env                          ← NEVER committed
├─ .env.example
├─ .gitignore  pyproject.toml  uv.lock  README.md
```

Rules that keep it readable for teammates who do not code:
- One file = one job. A handler never contains SQL; a repository never calls Telegram.
- A handler is: parse the command, call one service method, send one reply.
- Read the file names top to bottom and you can tell what the bot does.

---

## 6. Database contract

Your database repo already defines (per `DATABASE_ACCESS.md`): schema **`telegram`**, tables `tiers`, `bot_users`, `wallets`, `user_wallets`, view `watched_wallets`, login `app_telegram_bot` (member of `grp_telegram_write`, up to 15 connections), reached through PgBouncer `:6432`.

> **Reality check (2026-12-15):** the init scripts in the database repo (commit `690f684`) do not match the paragraph above. `bot_users` and `wallets` have broken SQL, there is no `user_wallets` table, the login is `usr_telegram_bot`, and the roles `grp_owner` / `grp_telegram_write` do not exist there. Check the live database before trusting either description (see CLAUDE.md, Data Models).

**Changes 01a and 01b write the real column names into `docs/db-contract.md`.** Everything below is a *sketch* adapted from SQL I tested earlier in a sandbox with different table names. Retest it after you adapt it to your real columns.

New migrations go in the **database repo**: `migrations/telegram/002_alerts.sql`, starting with `SET ROLE grp_owner;` and `SET search_path = telegram;` so the default privileges give the bot access.

```sql
-- migrations/telegram/002_alerts.sql  (sketch: adjust FK targets to the real primary keys)
SET ROLE grp_owner;
SET search_path = telegram;
BEGIN;

CREATE TABLE IF NOT EXISTS trade_events (
  id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  wallet_address TEXT        NOT NULL CHECK (wallet_address ~ '^0x[0-9a-f]{40}$'),
  tx_hash        TEXT        NOT NULL,
  token_id       TEXT        NOT NULL,
  side           TEXT        NOT NULL CHECK (side IN ('BUY','SELL')),
  price          NUMERIC     NOT NULL,
  size           NUMERIC     NOT NULL,
  usdc_size      NUMERIC,
  market_title   TEXT,
  outcome        TEXT,
  market_slug    TEXT,
  traded_at      TIMESTAMPTZ NOT NULL,
  seen_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  -- the API gives no log index, so identical fills inside one transaction can collapse into one
  -- row; accepted for the MVP, revisit if the probe shows it happens
  UNIQUE (wallet_address, tx_hash, token_id, side, price, size)
);
CREATE INDEX IF NOT EXISTS trade_events_wallet_time_idx ON trade_events (wallet_address, traded_at DESC);

CREATE TABLE IF NOT EXISTS alert_outbox (
  id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  event_id   BIGINT      NOT NULL REFERENCES trade_events(id),
  user_id    BIGINT      NOT NULL REFERENCES bot_users(id),      -- adjust to the real PK
  status     TEXT        NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','sending','sent','failed')),
  attempts   INT         NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  claimed_at TIMESTAMPTZ,
  sent_at    TIMESTAMPTZ,
  UNIQUE (event_id, user_id)
);
CREATE INDEX IF NOT EXISTS alert_outbox_open_idx ON alert_outbox (id) WHERE status IN ('pending','sending');

CREATE TABLE IF NOT EXISTS wallet_cursors (
  wallet_address TEXT PRIMARY KEY,
  last_trade_ts  TIMESTAMPTZ NOT NULL,
  updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMIT;
```

**Store a trade and queue its alerts in one statement** (the pattern I tested; adjust the join to your real `user_wallets` columns):

```sql
WITH ins AS (
  INSERT INTO trade_events (wallet_address, tx_hash, token_id, side, price, size, usdc_size,
                            market_title, outcome, market_slug, traded_at)
  VALUES (%(wallet_address)s, %(tx_hash)s, %(token_id)s, %(side)s, %(price)s, %(size)s, %(usdc_size)s,
          %(market_title)s, %(outcome)s, %(market_slug)s, %(traded_at)s)
  ON CONFLICT DO NOTHING                      -- a trade seen twice inserts nothing
  RETURNING id, wallet_address
)
INSERT INTO alert_outbox (event_id, user_id)
SELECT ins.id, uw.user_id
FROM ins
JOIN wallets w       ON w.address = ins.wallet_address        -- adjust names
JOIN user_wallets uw ON uw.wallet_id = w.id                   -- adjust names
ON CONFLICT DO NOTHING;
```
Why one statement: a crash can never leave a trade stored without its alerts.

**Claim a batch for sending** (tested pattern): `UPDATE alert_outbox SET status='sending', attempts=attempts+1, claimed_at=now() WHERE id IN (SELECT id FROM alert_outbox WHERE status='pending' ORDER BY id LIMIT %s FOR UPDATE SKIP LOCKED) RETURNING ...`. `SKIP LOCKED` means two dispatchers never take the same row.

**Limits and "who tracks what"** (change 01a for now, tiers later): the limit comes from `Settings.wallet_limit(telegram_id)` (`TEAM_MAX_WALLETS` 15 for team members, `MAX_WALLETS_PER_USER` 8 for everyone else, both from `.env`). `WalletRepository.add` runs in ONE transaction: lock the user's row with `SELECT ... FOR UPDATE`, count the user's wallets, insert only if the count is below the limit, and return the `limit` result code otherwise. The lock makes two simultaneous `/track` commands queue up, so both cannot pass the count (the same pattern as the trigger I tested earlier, where 20 parallel inserts against a limit of 5 let exactly 5 through). A view `v_user_wallets` joins username, wallet address, label and tracked-since time. **Later**, after PostgreSQL is finished: move the check into a trigger driven by a tiers table (public, team, paid) so no future script can bypass it, and add tier and limit to the view.

**Connection rules:** the bot connects directly to PostgreSQL for now (port 5432; locally through the SSH tunnel). PgBouncer comes later; when it is added, switch to its port, pass `prepare_threshold=None` to the pool (otherwise repeated queries fail with `DuplicatePreparedStatement`) and never send `options=-c search_path=...` (PgBouncer rejects it). Always use fully-qualified `<schema>.<table>` names. Keep the pool at most 10 connections.

---

## 7. The changes (one OpenSpec change each)

### 00: `src-layout`
The source of truth is `openspec/changes/change-00-src-layout/` (proposal, design, specs, tasks). Done when `uv run python main.py` prints the settings without secrets, `git status` never lists `.env`, and a fresh `git clone` followed by `uv sync` and `uv run python main.py` works.

`.env.example`:
```dotenv
BOT_TOKEN=
TEAM_USER_IDS=
PM_BASE_URL=https://data-api.polymarket.com/v2
POLL_SECONDS=5
MAX_WALLETS_PER_USER=8
TEAM_MAX_WALLETS=15
DB_HOST=127.0.0.1        # dev: SSH tunnel to the VPS PostgreSQL; in Docker on the VPS: dev1_postgres
DB_PORT=5432             # direct to PostgreSQL; PgBouncer (6432) comes later
DB_NAME=
DB_USER=usr_telegram_bot
DB_PASSWORD=
```

### 01a: `minimal-bot-tables`  *(the SQL is later handed to the separate database repo; the contract doc lives in the bot repo)*
**Why:** the bot needs two tables to start adding wallets (users and wallets), and the database repo's SQL for them is currently broken. We define what the bot needs, test it on a scratch database, then give the same SQL to the database repo as its fix.

**Proposal prompt:**
> First record in `docs/db-contract.md` what really exists on the live database, using the three read-only queries from CLAUDE.md (schemas and owners, roles and connection limits, tables). Then describe the minimum the bot needs: `bot_users` (Telegram ID as the key or a unique column, username, notify mode, created_at) and `wallets` (one row per tracked wallet per user: user reference, `address` as lower-case `0x` plus 40 hex with a CHECK constraint, label, created_at, unique per user and address). Write the SQL in `docs/db-minimal-tables.sql`, apply it to a throwaway local PostgreSQL (Docker) and make sure it runs twice without error. Do not touch the live database or the database repo in this change.

**Tasks:**
- [ ] Run the three read-only queries on the live database through the SSH tunnel and record the answer (no passwords appear in them)
- [ ] Start a scratch PostgreSQL locally (Docker) and apply `docs/db-minimal-tables.sql` twice
- [ ] Write `docs/db-contract.md` (table, column, type, meaning), noting the database repo commit it was compared with (`git -C "D:\PostgreSQL server" rev-parse --short HEAD`)
- [ ] Hand the SQL to the database repo as its fix (a separate piece of work in that repo)

**Done when:** the SQL applies twice on the scratch database; a bad address and a duplicate (same user, same address) are both rejected by the database itself; `docs/db-contract.md` matches the scratch database.

**Ask Claude to explain:** why `CHECK` constraints and `UNIQUE (user, address)` belong in the database even when Python validates too.

### 01b: `alert-tables`  *(do before change 06; the SQL is written in the separate database repo)*
**Why:** the detector and dispatcher store trades and queue alerts, so these tables must exist first.

**Proposal prompt:**
> Using the real table and column names in `docs/db-contract.md`, adapt the section 6 SQL into a migration that creates `trade_events`, `alert_outbox`, `wallet_cursors` and a `v_user_wallets` view (username, wallet address, label, tracked-since time). It must run twice without error and be applied to the scratch database first. Test the "store a trade and queue alerts in one statement" query: a replayed trade queues 0 alerts and two users tracking the same wallet get two alerts. Update `docs/db-contract.md`.

**Tasks:**
- [ ] Adapt the section 6 SQL to the real names (privileges follow what the live database check showed: `SET ROLE grp_owner;` only if that role exists)
- [ ] Apply to the scratch database twice; test the one-statement store-and-fan-out query and the outbox claim query (two claims never overlap)
- [ ] Commit the migration in the **database repo**, then apply it on the VPS through the tunnel with an account that can create tables
- [ ] Verify as the bot login: it can INSERT into `trade_events` and cannot CREATE TABLE
- [ ] Update `docs/db-contract.md` with the new tables, noting the database repo commit

**Done when:** the tests above pass and `SELECT * FROM <schema>.v_user_wallets` shows usernames next to wallets.

**Ask Claude to explain:** why `SET ROLE` matters for privileges on new tables (if the owner role exists); what `FOR UPDATE SKIP LOCKED` prevents.

### 02: `db-layer`
**Why:** one place owns the connection pool and every SQL statement; the rest of the app never touches SQL.

**Proposal prompt:**
> Add `db/database.py` with a `Database` class that owns a psycopg_pool.AsyncConnectionPool (min 1, max 8, `open=False`, `dict_row`; `prepare_threshold=None` is added when PgBouncer comes later) built from Settings, with `async open()`, `async close()` and `connection()`. Add repository classes in `db/repositories/`: `UserRepository` (upsert user by telegram_id and refresh username) and `WalletRepository` (add, remove, list for a user; list distinct watched addresses). `add` runs in ONE transaction: lock the user's row with `SELECT ... FOR UPDATE`, count the user's wallets, insert only if the count is below `Settings.wallet_limit(telegram_id)`, otherwise return a `limit` result; a duplicate returns `duplicate`. `TradeRepository`, `OutboxRepository` and `CursorRepository` are added later (changes 06 and 07), once change 01b has created their tables. SQL uses `%s` / named placeholders and the table names from `docs/db-contract.md`. Add tests that run against a local scratch database directly.

**Tasks:**
- [ ] `Database` class; `main.py` opens it and closes it on shutdown
- [ ] `UserRepository` and `WalletRepository` with tests: add, duplicate, limit reached (a wallet over `wallet_limit` is refused; team and regular limits differ), parallel adds never exceed the limit, a wallet untracked by one user stays with the other

**Done when:** `uv run pytest tests/db` is green against a scratch database.

**Ask Claude to explain:** what a connection pool is and why the pool is created once per process; `ON CONFLICT` vs "select then insert".

### 03: `start-and-registration`
**Why:** the bot is open to everyone, so `/start` is where a user first appears in the database. It needs `UserRepository` from change 02.

**Proposal prompt:**
> Add `bot/factory.py` that builds the aiogram `Bot` and `Dispatcher` and registers routers (database objects are passed to the dispatcher as dependencies). There is no whitelist middleware and no rejection message: every user may use the bot. Add `bot/handlers/start.py` with `/start`: it registers the user (upsert by Telegram ID, refreshing the username) through `UserRepository`, then shows a welcome text, the command list and a short privacy note: "PolyPing stores your Telegram ID and the wallets you track, to send you alerts." Add `bot/keyboards.py` with the reply-keyboard menu.

**Tasks:**
- [ ] Factory builds `Bot` (HTML parse mode) and `Dispatcher`, registers the routers
- [ ] `/start` registers the user, replies with welcome + privacy note + reply keyboard (Track/Untrack, My wallets, Positions, Notify mode, My plan, Help)
- [ ] Test with mocked updates: a new user is registered and gets the welcome with the privacy note; a second `/start` does not create a second row

**Done when:** from a Telegram account that is not in `TEAM_USER_IDS`, `/start` shows the menu and the privacy note, and the user has a row in `bot_users`; nobody gets a rejection.

### 04: `wallet-commands`
**Why:** this is how wallets enter the system.

**Proposal prompt:**
> Add `services/wallet_service.py` (`WalletService`) and `bot/handlers/wallets.py` for `/track <address> [label]`, `/untrack <address>`, `/list`. The service normalises addresses (0x plus 40 hex, lower-cased), calls the repositories (making sure the user's row exists first), and returns a result code: added, duplicate, limit, bad_address, removed, not_tracked. Handlers only parse the command, call the service, and map the result code to a plain-language reply. When one user untracks a wallet another user still tracks, the other user keeps it. `/list` shows labels and addresses, HTML-escaped. If the probe (change 05) shows `user=` needs the proxy wallet, resolve the pasted profile address to the proxy wallet before storing.

**Done when:** two users track the same wallet; one untracks it and the other still sees it in `/list`; a bad address is rejected; a regular user's 9th wallet is refused with a clear message (limit from `Settings.wallet_limit()`: 8 regular, 15 team) while the other user can still add their own.

### 05: `polymarket-client-and-probe`
**Why:** the PROBE items in section 3 decide how detection works. Do this before writing the detector.

**Proposal prompt:**
> First add `scripts/probe_api.py` (see appendix) and record in `docs/api-notes.md` what the real responses look like for one known active wallet: trade type name, whether maker fills appear, item field names for activity, trades and positions, rate-limit headers, and typical delay. Then add `polymarket/client.py` with `PolymarketClient` (one shared `httpx.AsyncClient`, timeout, `async get_activity(user, start, cursor)`, `get_positions(user)`, cursor pagination helper that resends identical filters, retry with exponential backoff and jitter on 5xx and network errors, and on HTTP 429 wait for `Retry-After`), `polymarket/models.py` (`Trade`, `Position` dataclasses with `from_api()` that raise a clear error on missing fields), and `polymarket/source.py` (abstract `TradeSource` with `async fetch_new_trades(address, since) -> list[Trade]`). Write unit tests with a fake HTTP transport using recorded sample responses.

**Tasks:**
- [ ] Run the probe on 2 wallets (one very active, one quiet); save the raw JSON samples into `tests/fixtures/`
- [ ] Update section 3 of this plan with the real answers
- [ ] Client + models + tests with the fixtures; 429 and 5xx behaviour tested with a fake transport

**Done when:** `PolymarketClient` returns parsed `Trade` objects for a real wallet, tests pass offline, and `docs/api-notes.md` lists every PROBE answer.

**Ask Claude to explain:** cursor vs offset pagination and why changing a filter mid-walk breaks it; exponential backoff with jitter.

### 06: `trade-detector`
**Why:** this is the heart of the bot: noticing new trades without sending duplicates or flooding old history.

**Proposal prompt:**
> Also add `TradeRepository` and `CursorRepository` in `db/repositories/` (SQL from plan section 6, names from `docs/db-contract.md`), with tests that a replayed trade queues 0 alerts and that a cursor never moves backwards. Add `polymarket/activity_source.py` (`ActivityTradeSource(TradeSource)`) and `services/wallet_monitor.py` (`WalletMonitor`). Every `POLL_SECONDS` the monitor loads the distinct watched addresses, and for each (bounded concurrency, e.g. 5 at a time) asks the source for trades since the wallet's cursor minus a 30 second overlap, stores each trade through `TradeRepository` (which fans out to subscribers in the same statement), then advances the cursor to the newest trade time. A wallet with no cursor gets its cursor set to now, so tracking a wallet never replays history. One failing wallet must not stop the others; log the error and carry on. The monitor exposes `start()` and `stop()` and is cancelled cleanly on shutdown.

**Tasks:**
- [ ] `ActivityTradeSource` using the probe's confirmed query (activity with trade type, ascending, `start=`, cursor pagination), or `/v2/trades?taker_only=false` if the probe says maker fills are missing
- [ ] First-seen wallet rule (cursor = now)
- [ ] 30 s overlap + database dedupe so late-indexed trades are not lost and are never sent twice
- [ ] Tests with a fake `TradeSource`: new trade queued for each subscriber, replay queues 0, one wallet raising does not stop the loop, a newly tracked wallet does not alert on old trades
- [ ] (Deferred review finding from change 00) Settings reject zero and negative numbers: a minimum per number, for example `POLL_SECONDS >= 1`
- [ ] (Deferred review finding from change 00) `main.py` prints config errors to stderr

**Done when:** with a real active test wallet tracked, a trade it places appears as `pending` outbox rows for each tracker within one or two poll cycles of the API showing it; restarting the bot does not re-queue old trades.

### 07: `alert-dispatcher`
**Why:** delivering the message reliably, within Telegram's limits.

**Proposal prompt:**
> Also add `OutboxRepository` in `db/repositories/` (claim a batch, mark sent, retry or failed, reclaim stuck rows), with a test that two claims never overlap. Add `bot/formatters.py` (`format_alert(row, mode)`, plain function, HTML-escaped; `full` is multi-line with wallet label, BUY/SELL, shares, price, market title, outcome, USDC value, short tx link; `compact` is one line) and `services/outbox_dispatcher.py` (`OutboxDispatcher`). The dispatcher loop reclaims rows stuck in `sending` for over 60 seconds, claims a batch, sends each message, and marks it sent. On `TelegramRetryAfter` it requeues the row and waits the requested time; on `TelegramForbiddenError` (user blocked the bot) it marks the row failed without retrying; on any other error it retries up to 5 attempts and then marks it failed. Sleep about 50 ms between sends to stay under Telegram's rate limits. Start it from `Application` alongside polling.

**Done when:** an end-to-end test with a fake `send` function delivers once per subscriber, a replayed trade sends nothing, killing the process mid-batch and restarting sends the remaining messages (a rare duplicate is accepted), and a blocked user does not stall others.

### 08: `positions-command`
**Why:** the "what do they hold now" half of the bot.

**Proposal prompt:**
> Add `services/positions_service.py` and `bot/handlers/positions.py` for `/positions [address]`. With no argument show positions for each of the user's tracked wallets (top 10 by current value each). Use `PolymarketClient.get_positions` (status OPEN) with a 30 second in-memory cache per address so repeated taps do not hit the API. Format with market title, outcome, shares, average price and current value, HTML-escaped. If the API fails, reply with a short message and do not crash. Field names come from the probe.

**Done when:** `/positions` matches what the wallet's Polymarket page shows for open positions; tapping it five times in 10 seconds makes one API call.

### 09: `settings`
**Why:** per-user alert style and a visible limit.

**Proposal prompt:**
> Add `bot/handlers/settings.py` with `/notifymode full|compact` and `/plan`, which shows "X of N wallets" (N from `Settings.wallet_limit(telegram_id)`) and the alert style. There is no `/adduser`: access is open, and `TEAM_USER_IDS` only decides the higher limit.

**Done when:** `/plan` shows "X of 8 wallets" for a regular user and "X of 15 wallets" for a team member; `/notifymode compact` changes how that user's alerts look.

### 10: `reliability`
**Why:** a 24/7 bot fails in boring ways: network drops, slow API, restarts.

**Proposal prompt:**
> Add graceful shutdown to `Application` (cancel monitor, dispatcher and polling, close the HTTP client and pool in order), structured logging with wallet address and trade hash in messages, a "silent too long" watchdog that sends a message to the `TEAM_USER_IDS` members if the monitor has completed no successful poll cycle for N minutes, and a periodic summary log line (wallets watched, trades stored, alerts sent, failures). Make sure one slow API call cannot block the Telegram handlers (everything is async; calls have timeouts).

**Done when:** pulling the network for 2 minutes and restoring it makes the bot recover without a restart, trades made during the gap still alert (the cursor and overlap cover them), and team members get a watchdog message during the outage.

### 11: `deploy`
**Why:** run it on the VPS with the laptop off.

**Proposal prompt:**
> Add a `Dockerfile` (python slim, uv or pip install from the lockfile, non-root user, `CMD python main.py`), `.dockerignore` (including `.venv/`, `.env`, `tests/`), a `docker-compose.yml` for the bot service attached to the external Docker network `alpha1_vps_network` (where PostgreSQL runs), `restart: unless-stopped`, `env_file: .env`, and `DB_HOST=dev1_postgres`, `DB_PORT=5432`. Add `deploy.sh`: `set -euo pipefail`, `git pull --ff-only`, `docker compose build`, `docker compose up -d --no-deps bot`, then tail the last 20 log lines. Add a short `docs/deploy.md` with the order for schema changes: push the database repo, migrate on the VPS, update `docs/db-contract.md` in this repo, then deploy.

**Notes:**
- The external network is `alpha1_vps_network` (explicit `name:` in `production-docker-compose.yaml`).
- Inside `alpha1_vps_network`, containers reach Postgres at `dev1_postgres:5432` and PgBouncer at `dev1_pgbouncer:5432` (6432 is only the host-published port), so `DB_HOST=pgbouncer` / `DB_PORT=6432` there is wrong. The bot uses Postgres directly until PgBouncer is added.
- The VPS database stack runs from its own clone of the database repo; the bot never needs those files.
- If the bot repo is private, the VPS needs read access to it (a deploy key).

**Done when:** the container runs on the VPS, `/start` answers, a tracked wallet's trade alerts arrive, and `docker compose restart bot` loses nothing.

### 14 (later): `subscriptions-and-payments`  *(after the MVP)*
**Why:** the free limits (15 team / 8 everyone else) are a placeholder; paying users will get a higher limit.

**Proposal prompt:** to be written after the MVP. Expected scope: a tiers table (public, team, paid) replaces `Settings.wallet_limit()`, a database trigger enforces it, and a payment flow upgrades a user to paid.

### 12: `onchain-source`  *(optional, after v1.0 is stable)*
**Why:** polling has a latency floor and rate limits; reading chain events removes both, at the cost of an RPC provider and ABI work.

**Proposal prompt:**
> Implement a second `TradeSource` that subscribes to the exchange `OrderFilled` events over a WebSocket RPC provider, decodes them, and feeds the same `WalletMonitor` storage path. First verify the event ABI and the current exchange addresses from the official contracts page; section 3 lists the addresses found but the V2 contract and event details are unverified. Keep polling as the fallback and as the gap-filler after reconnects.

**Done when:** a trade shows up through the chain source before the API source reports it, and both sources produce one alert (the dedupe key must agree between them).

### 13: `add-database-submodule`  *(later, when PostgreSQL is finished)*
**Why:** once the schema stops changing every day, pinning it in the bot repo records which database version the code expects and puts the migrations next to the code for Claude CLI.

**Proposal prompt:**
> Add the kairos-database repository to this repo as a git submodule at `database/`, following on from the finished PostgreSQL work. Add `database/` to `.dockerignore`. Update `deploy.sh` to run `git submodule update --init --recursive` after `git pull`. Update `docs/db-contract.md` so it states which database commit it matches. Document three rules in `docs/deploy.md`: treat `database/` as read-only from this repo, bump the pointer only after the migration has been applied on the VPS, and never commit inside the VPS copy.

**Tasks:**
- [ ] Confirm the database repo has no secrets or data dumps (`git ls-files` check)
- [ ] `git submodule add -b main https://github.com/MaxSvid/PostgreSQL-server.git database`; commit `.gitmodules` and the pointer
- [ ] `git config --global push.recurseSubmodules check`
- [ ] Update `.dockerignore`, `deploy.sh`, `docs/deploy.md`
- [ ] If the repo is private, give the VPS read access to it

**Done when:** `git clone --recurse-submodules` gives a populated `database/`, the deploy script still works on the VPS, and the bot image does not contain `database/`.

---

## 8. MVP acceptance checklist

- [ ] Any Telegram user can `/start`, is registered and sees the privacy note; nobody is rejected
- [ ] Team members (`TEAM_USER_IDS`) can track up to 15 wallets and everyone else up to 8; the next one is refused; changing a limit is a one-line `.env` edit (tiers and subscriptions come later)
- [ ] Tracking a wallet never replays its history
- [ ] A new trade reaches every tracker once (rare duplicate after a crash accepted)
- [ ] `/positions` matches Polymarket's own view and is cached
- [ ] `SELECT * FROM telegram.v_user_wallets` shows usernames next to wallets
- [ ] Bot survives a 2-minute network loss and a container restart
- [ ] No secrets in either git repo
- [ ] Runs on the VPS directly against PostgreSQL (PgBouncer later), with the laptop off

## 9. Appendix: API probe script (not yet run; the PROBE answers come from it)

```python
# scripts/probe_api.py
# Run: uv run python scripts/probe_api.py 0xWALLET_ADDRESS
import asyncio, json, sys
import httpx

BASE = "https://data-api.polymarket.com/v2"

async def main(wallet: str) -> None:
    calls = [
        ("activity (any type)", "/activity", {"user": wallet, "limit": 3}),
        ("activity type=TRADE", "/activity", {"user": wallet, "type": "TRADE", "limit": 3}),
        ("trades taker_only=false", "/trades", {"user": wallet, "limit": 3, "taker_only": "false"}),
        ("positions", "/positions", {"user": wallet, "limit": 3}),
    ]
    async with httpx.AsyncClient(timeout=15) as client:
        for name, path, params in calls:
            r = await client.get(BASE + path, params=params)
            print(f"\n=== {name}: HTTP {r.status_code}")
            try:
                print(json.dumps(r.json(), indent=2)[:2000])
            except ValueError:
                print(r.text[:500])
            interesting = {k: v for k, v in r.headers.items() if "limit" in k.lower() or "retry" in k.lower()}
            print("rate-limit headers:", interesting or "none")

asyncio.run(main(sys.argv[1]))
```

## 10. Suggested order and rough effort

| Order | Change | Size |
|---|---|---|
| 1 | 00 foundation | S |
| 2 | 01a minimal bot tables (scratch database first) | S |
| 3 | 02 db layer (Database, UserRepository, WalletRepository) | M |
| 4 | 03 start and registration | S |
| 5 | 04 wallet commands | M |
| 6 | 05 client and probe | M |
| 7 | 01b alert tables (database repo) | M |
| 8 | 06 trade detector (adds TradeRepository, CursorRepository) | L |
| 9 | 07 alert dispatcher (adds OutboxRepository) | M |
| 10 | 08 positions | M |
| 11 | 09 settings | S |
| 12 | 10 reliability | M |
| 13 | 11 deploy | M |
| 14 | 12 on-chain source (optional) | L |
| later | 14 subscriptions and payments (tiers table public / team / paid, database trigger), then 13 add the database submodule (after PostgreSQL is finished) | M |

The bot needs only two tables to start (01a). The alert tables (01b) are needed before change 06. Changes 03 and 05 can run in parallel on different branches, because neither depends on the other; everything else is sequential. Change 03 comes after 02 because `/start` registers the user through `UserRepository`.
 