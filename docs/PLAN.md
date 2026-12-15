# Kairos Alerts Bot: Build Plan (for OpenSpec)

Telegram bot that watches Polymarket wallets and sends each tracked wallet's new trades to the team, using aiogram 3, psycopg 3 (async pool), the Polymarket Data API v2 and the existing, **separate** `kairos-database` (PostgreSQL behind PgBouncer). The database repo is not linked to the bot repo yet; it can be added as a git submodule once PostgreSQL is finished (change 13).

## 0. How to use this file

1. Work **one change at a time**, in order (section 7).
2. For each change: paste its **Proposal prompt** into `/opsx:propose`, review the generated tasks, run `/opsx:apply`, test against the **Done when** line, then `/opsx:archive`.
3. Never start a change whose dependencies are not archived.
4. If a fact marked **PROBE** turns out different from this plan, fix the plan first, then the code. A plan that disagrees with reality is worse than none.

---

## 1. Scope

**MVP (v1.0):**
- Only whitelisted Telegram users can use the bot.
- `/track <address> [label]`, `/untrack <address>`, `/list`.
- Every new trade by a tracked wallet is sent to everyone who tracks that wallet, within seconds to a few tens of seconds.
- `/positions` shows a wallet's open positions with market names.
- `/notifymode full|compact`, `/plan`.
- Limits: regular users track up to **5** wallets, team members up to **12** (a number in the database, not in code).
- You can see in the database which username tracks which wallet.
- Runs 24/7 in Docker on the VPS, talking to PostgreSQL through PgBouncer.

**Not in MVP:** the database submodule (change 13), historical backfill and PnL, wallet scoring, Hyperliquid, web dashboard, on-chain listener (kept as an optional later change, section 7 change 12), payments.

---

## 2. Decisions and the reasoning behind them

| # | Decision | Why |
|---|---|---|
| D1 | **Detect trades by polling the Data API v2** (`/v2/activity`) behind a `TradeSource` interface | It is the API you asked to use, needs no RPC provider, and is far simpler. The on-chain listener decided earlier needs the V2 exchange ABI and addresses, which I could not confirm. The interface lets you add the on-chain source later without touching the rest. Trade-off: latency equals your poll interval (default 5 s per cycle), and rate limits are unknown (PROBE). |
| D2 | **Database stays a separate repo for now; no submodule yet** | You are still building PostgreSQL, so its files change often, and a submodule would add a two-commit routine on every change. The bot only needs the database at runtime through PgBouncer, not its files. The bot's knowledge of the tables lives in `docs/db-contract.md`, copied by hand from the database repo. When PostgreSQL is finished, add the submodule (change 13) to pin the schema version. |
| D3 | **One database login (`app_telegram_bot`) for the whole bot process** | Your access doc defines this login. Splitting the bot and the detector into two logins is possible later but is premature complexity for one process. |
| D4 | **Outbox table for alerts**: detector writes "send X to user Y", dispatcher sends | A crash between "trade seen" and "message sent" loses nothing. At-least-once delivery (a rare duplicate after a crash is accepted). `LISTEN/NOTIFY` is avoided because PgBouncer transaction mode does not support it. |
| D5 | **Whitelist from `.env` (`ALLOWED_USER_IDS`)** for the MVP; later an admin `/adduser` | Matches how you run it today. Simple enough for non-coders to read. |
| D6 | **Limits live in the `tiers` table** (5 and 12) | Changing a limit is an `UPDATE`, not a deploy. Enforced in the database (trigger) so no future script can bypass it. |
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
| The real columns of `telegram.bot_users`, `wallets`, `user_wallets`, `tiers` | I only know the table names from your access doc. |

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
    DB -.-> PGB["PgBouncer :6432"]
```

One Python process, one asyncio event loop, three long-running tasks: aiogram polling, `WalletMonitor`, `OutboxDispatcher`. They share one connection pool.

---

## 5. Folder layout

Your project root: `D:\Kairos Core Projects\Bot Alerts`. Package name below is `kairos_alerts` (rename freely).

```
Bot Alerts/
├─ openspec/                     ← created by `openspec init`
├─ docs/
│   └─ db-contract.md            ← real tables/columns, copied by hand from the separate database repo (change 01)
├─ scripts/
│   └─ probe_api.py              ← one-off API probe (change 05)
├─ src/kairos_alerts/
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
│       ├─ middlewares/whitelist.py
│       ├─ handlers/ start.py wallets.py positions.py settings.py admin.py
│       ├─ keyboards.py
│       └─ formatters.py         ← format_alert, format_positions (plain functions)
├─ tests/
├─ main.py                       ← asyncio.run(Application().run())
├─ .env                          ← NEVER committed
├─ .env.example
├─ .gitignore  .python-version  pyproject.toml  uv.lock  README.md
```

Rules that keep it readable for teammates who do not code:
- One file = one job. A handler never contains SQL; a repository never calls Telegram.
- A handler is: parse the command, call one service method, send one reply.
- Read the file names top to bottom and you can tell what the bot does.

---

## 6. Database contract

Your database repo already defines (per `DATABASE_ACCESS.md`): schema **`telegram`**, tables `tiers`, `bot_users`, `wallets`, `user_wallets`, view `watched_wallets`, login `app_telegram_bot` (member of `grp_telegram_write`, up to 15 connections), reached through PgBouncer `:6432`.

**Change 01 copies the real column names into `docs/db-contract.md`.** Everything below is a *sketch* adapted from SQL I tested earlier in a sandbox with different table names. Retest it after you adapt it to your real columns.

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

**Limits and "who tracks what"** (change 01): a trigger on `user_wallets` that counts the user's wallets against `tiers.max_wallets`, locking the user row first so two simultaneous `/track` commands cannot both pass (I tested this lock pattern earlier: 20 parallel inserts against a limit of 5 let exactly 5 through). Tier rows: `user = 5`, `team = 12`. A view `v_user_wallets` joins username, tier, limit, wallet address, label and tracked-since time.

**Connection rules:** the bot connects through PgBouncer (transaction mode), so the pool must pass `prepare_threshold=None` (otherwise repeated queries fail with `DuplicatePreparedStatement`). Do not send `options=-c search_path=...`; PgBouncer rejects it. Use fully-qualified `telegram.table` names, or set the role's `search_path` once in the database repo. Keep the pool at most 10 connections (the login limit is 15).

---

## 7. The changes (one OpenSpec change each)

### 00: `project-foundation`
**Why:** everything else builds on a repo that runs, loads settings and never commits secrets.

**Proposal prompt (paste into `/opsx:propose`):**
> Set up the repository for the Kairos alerts bot. The project is a uv project with a `src/` layout at the repo root. Create the package `src/kairos_alerts/` with the folders from plan section 5 (empty `__init__.py` files). Make the package importable by adding a hatchling build-system to `pyproject.toml`. Add dependencies: aiogram, psycopg[binary], psycopg-pool, httpx, python-dotenv; dev: pytest, pytest-asyncio. Add `config.py` with a `Settings` dataclass loaded from `.env` (BOT_TOKEN, ALLOWED_USER_IDS as a set of ints, DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD, POLL_SECONDS, PM_BASE_URL) that fails with a clear message if something required is missing. Add `logging_setup.py`, `.env.example`, and make `main.py` start and print the loaded non-secret settings. `.env` must be git-ignored.

**Tasks:**
- [ ] Create the GitHub repo, `git init`, first commit (check `.gitignore` contains `.env`, `.venv/`, `__pycache__/`)
- [ ] `uv add aiogram "psycopg[binary]" psycopg-pool httpx python-dotenv` and `uv add --dev pytest pytest-asyncio`
- [ ] `pyproject.toml`: build-system (hatchling), and `[tool.hatch.build.targets.wheel] packages = ["src/kairos_alerts"]`; run `uv sync`
- [ ] `openspec init`, create `CLAUDE.md` (project facts) and keep `.claude/RULES.md` as you have it elsewhere
- [ ] `.env.example` with empty values; real `.env` locally only
- [ ] `config.py`, `logging_setup.py`, `main.py` prints "settings OK"

**Done when:** `uv run python main.py` prints the settings without secrets; `git status` never lists `.env`; a fresh `git clone` followed by `uv sync` and `uv run python main.py` works on another machine.

**Ask Claude to explain:** what a `src` layout is and why `uv sync` needs a build system for it.

`.env.example`:
```dotenv
BOT_TOKEN=
ALLOWED_USER_IDS=111111111,222222222
DB_HOST=127.0.0.1        # dev: SSH tunnel to the VPS PgBouncer; on the VPS: pgbouncer
DB_PORT=6432
DB_NAME=appdb
DB_USER=app_telegram_bot
DB_PASSWORD=
POLL_SECONDS=5
PM_BASE_URL=https://data-api.polymarket.com/v2
```

### 01: `db-contract-and-migrations`  *(the SQL is written in the separate database repo; the contract doc lives in the bot repo)*
**Why:** the bot must be written against the real tables, and the alert tables must exist before any bot code uses them.

**Proposal prompt:**
> In the kairos-database repo, document the existing `telegram` schema (tables, columns, keys, the `watched_wallets` view, the `tiers` data) into `docs/db-contract.md` in the bot repo. Then add migration `migrations/telegram/002_alerts.sql` creating `trade_events`, `alert_outbox` and `wallet_cursors`, a limit-enforcement trigger on the table linking users to wallets (using `tiers.max_wallets`, locking the user row), tier rows `user=5` and `team=12`, and a `v_user_wallets` view showing username, tier, limit, wallet address, label and when it was tracked. The migration must start with `SET ROLE grp_owner;`, run twice without error, and be applied to a throwaway database first.

**Tasks:**
- [ ] Open the database repo in its own folder, read `migrations/telegram/001_*.sql` and `init/03_telegram_roles.sql`; write `docs/db-contract.md` in the bot repo (table, column, type, meaning). Paste the two files to Claude to speed this up (they contain no secrets)
- [ ] Adapt the section 6 SQL to the real column names; commit in the **database repo**
- [ ] Apply to a scratch copy first, then on the VPS (`migrate.sh` or `psql` via the tunnel as `person_senior_dev`)
- [ ] Verify as `app_telegram_bot`: can `INSERT` into `trade_events`, cannot `CREATE TABLE`; a 6th wallet for a `user` tier is rejected; a team member can reach 12
- [ ] In the bot repo: update `docs/db-contract.md` with the three new tables and the view, and note the database repo commit it matches (`git -C <database folder> rev-parse --short HEAD`)

**Done when:** the three self-tests above pass, and `SELECT * FROM telegram.v_user_wallets` shows usernames next to wallets.

**Ask Claude to explain:** why `SET ROLE grp_owner` matters for privileges on new tables; what `FOR UPDATE` on the user row prevents.

### 02: `db-layer`
**Why:** one place owns the connection pool and every SQL statement; the rest of the app never touches SQL.

**Proposal prompt:**
> Add `db/database.py` with a `Database` class that owns a psycopg_pool.AsyncConnectionPool (min 1, max 8, `open=False`, `prepare_threshold=None`, `dict_row`) built from Settings, with `async open()`, `async close()` and `connection()`. Add repository classes in `db/repositories/`: `UserRepository` (upsert user by telegram_id and refresh username; get tier and limit), `WalletRepository` (add, remove, list for a user; list distinct watched addresses), `TradeRepository` (store trade and fan out to subscribers in one statement, returning the number of alerts queued), `OutboxRepository` (claim batch with FOR UPDATE SKIP LOCKED, mark sent, mark retry or failed, reclaim stuck rows), `CursorRepository` (get and advance last trade time per wallet; never moves backwards). SQL uses `%s` / named placeholders and fully qualified `telegram.` names. Add tests that run against a local scratch database through PgBouncer or directly.

**Tasks:**
- [ ] `Database` class; `main.py` opens it and closes it on shutdown
- [ ] Each repository with the matching tests (add, duplicate, limit reached, shared wallet untracked by one user, replayed trade inserts 0 alerts, two claims never overlap, cursor never goes back)
- [ ] Run the same 10 queries 20 times through PgBouncer (guards against the prepared-statement error)

**Done when:** `uv run pytest tests/db` is green against a scratch database, including the PgBouncer run.

**Ask Claude to explain:** what a connection pool is and why the pool is created once per process; `ON CONFLICT` vs "select then insert".

### 03: `whitelist-and-start`
**Why:** nothing else should be reachable by strangers.

**Proposal prompt:**
> Add `bot/factory.py` that builds the aiogram `Bot` and `Dispatcher`, registers routers, and passes the `Database` instance into handlers. Add `bot/middlewares/whitelist.py`: a middleware that, for messages and callback queries, answers "You are not authorized to use it." and stops if `from_user.id` is not in `Settings.allowed_user_ids`, otherwise upserts the user and continues. Add `bot/handlers/start.py` with `/start` (welcome text and command list) and `bot/keyboards.py` with the reply-keyboard menu. Keep the middleware to a few lines of logic that non-programmers can read.

**Tasks:**
- [ ] Middleware registered for both `dp.message` and `dp.callback_query`
- [ ] `/start` text + reply keyboard (Track/Untrack, My wallets, Positions, Notify mode, My plan, Help)
- [ ] Test with mocked updates: allowed user gets the welcome, stranger gets the rejection, handler never runs for the stranger

**Done when:** from a second Telegram account not in the whitelist, every message and button press gets the rejection; allowed users see the menu.

### 04: `wallet-commands`
**Why:** this is how wallets enter the system.

**Proposal prompt:**
> Add `services/wallet_service.py` (`WalletService`) and `bot/handlers/wallets.py` for `/track <address> [label]`, `/untrack <address>`, `/list`. The service normalises addresses (0x plus 40 hex, lower-cased), calls the repositories, and returns a result code: added, duplicate, limit, bad_address, removed, not_tracked. Handlers only parse the command, call the service, and map the result code to a plain-language reply. When one user untracks a wallet another user still tracks, the other user keeps it. `/list` shows labels and addresses, HTML-escaped. If the probe (change 05) shows `user=` needs the proxy wallet, resolve the pasted profile address to the proxy wallet before storing.

**Done when:** two allowed users track the same wallet; one untracks it and the other still sees it in `/list`; a bad address is rejected; the 6th wallet of a `user`-tier account is refused with a clear message while a `team` account can add up to 12.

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
> Add `polymarket/activity_source.py` (`ActivityTradeSource(TradeSource)`) and `services/wallet_monitor.py` (`WalletMonitor`). Every `POLL_SECONDS` the monitor loads the distinct watched addresses, and for each (bounded concurrency, e.g. 5 at a time) asks the source for trades since the wallet's cursor minus a 30 second overlap, stores each trade through `TradeRepository` (which fans out to subscribers in the same statement), then advances the cursor to the newest trade time. A wallet with no cursor gets its cursor set to now, so tracking a wallet never replays history. One failing wallet must not stop the others; log the error and carry on. The monitor exposes `start()` and `stop()` and is cancelled cleanly on shutdown.

**Tasks:**
- [ ] `ActivityTradeSource` using the probe's confirmed query (activity with trade type, ascending, `start=`, cursor pagination), or `/v2/trades?taker_only=false` if the probe says maker fills are missing
- [ ] First-seen wallet rule (cursor = now)
- [ ] 30 s overlap + database dedupe so late-indexed trades are not lost and are never sent twice
- [ ] Tests with a fake `TradeSource`: new trade queued for each subscriber, replay queues 0, one wallet raising does not stop the loop, a newly tracked wallet does not alert on old trades

**Done when:** with a real active test wallet tracked, a trade it places appears as `pending` outbox rows for each tracker within one or two poll cycles of the API showing it; restarting the bot does not re-queue old trades.

### 07: `alert-dispatcher`
**Why:** delivering the message reliably, within Telegram's limits.

**Proposal prompt:**
> Add `bot/formatters.py` (`format_alert(row, mode)`, plain function, HTML-escaped; `full` is multi-line with wallet label, BUY/SELL, shares, price, market title, outcome, USDC value, short tx link; `compact` is one line) and `services/outbox_dispatcher.py` (`OutboxDispatcher`). The dispatcher loop reclaims rows stuck in `sending` for over 60 seconds, claims a batch, sends each message, and marks it sent. On `TelegramRetryAfter` it requeues the row and waits the requested time; on `TelegramForbiddenError` (user blocked the bot) it marks the row failed without retrying; on any other error it retries up to 5 attempts and then marks it failed. Sleep about 50 ms between sends to stay under Telegram's rate limits. Start it from `Application` alongside polling.

**Done when:** an end-to-end test with a fake `send` function delivers once per subscriber, a replayed trade sends nothing, killing the process mid-batch and restarting sends the remaining messages (a rare duplicate is accepted), and a blocked user does not stall others.

### 08: `positions-command`
**Why:** the "what do they hold now" half of the bot.

**Proposal prompt:**
> Add `services/positions_service.py` and `bot/handlers/positions.py` for `/positions [address]`. With no argument show positions for each of the user's tracked wallets (top 10 by current value each). Use `PolymarketClient.get_positions` (status OPEN) with a 30 second in-memory cache per address so repeated taps do not hit the API. Format with market title, outcome, shares, average price and current value, HTML-escaped. If the API fails, reply with a short message and do not crash. Field names come from the probe.

**Done when:** `/positions` matches what the wallet's Polymarket page shows for open positions; tapping it five times in 10 seconds makes one API call.

### 09: `settings-and-admin`
**Why:** per-user alert style, visible limits, and a way to let new users in without editing `.env`.

**Proposal prompt:**
> Add `bot/handlers/settings.py` with `/notifymode full|compact` and `/plan` (wallets used, limit from the user's tier, alert style), and `bot/handlers/admin.py` with `/adduser <telegram_id> [tier]` and `/users` restricted to team-tier users, which add or list users in `bot_users` so the whitelist can move from `.env` to the database. Keep `ALLOWED_USER_IDS` as the bootstrap admin list.

**Done when:** a team member adds a regular user by Telegram ID; that user can `/track` up to 5 wallets and no more; `/users` shows who tracks what count.

### 10: `reliability`
**Why:** a 24/7 bot fails in boring ways: network drops, slow API, restarts.

**Proposal prompt:**
> Add graceful shutdown to `Application` (cancel monitor, dispatcher and polling, close the HTTP client and pool in order), structured logging with wallet address and trade hash in messages, a "silent too long" watchdog that sends a message to the admin chat if the monitor has completed no successful poll cycle for N minutes, and a periodic summary log line (wallets watched, trades stored, alerts sent, failures). Make sure one slow API call cannot block the Telegram handlers (everything is async; calls have timeouts).

**Done when:** pulling the network for 2 minutes and restoring it makes the bot recover without a restart, trades made during the gap still alert (the cursor and overlap cover them), and the admin gets a watchdog message during the outage.

### 11: `deploy`
**Why:** run it on the VPS with the laptop off.

**Proposal prompt:**
> Add a `Dockerfile` (python slim, uv or pip install from the lockfile, non-root user, `CMD python main.py`), `.dockerignore` (including `.venv/`, `.env`, `tests/`), a `docker-compose.yml` for the bot service attached to the same external Docker network as PgBouncer, `restart: unless-stopped`, `env_file: .env`, and `DB_HOST=pgbouncer`, `DB_PORT=6432`. Add `deploy.sh`: `set -euo pipefail`, `git pull --ff-only`, `docker compose build`, `docker compose up -d --no-deps bot`, then tail the last 20 log lines. Add a short `docs/deploy.md` with the order for schema changes: push the database repo, migrate on the VPS, update `docs/db-contract.md` in this repo, then deploy.

**Notes:**
- The external network name: your access doc's diagram says `alpha1_vps_network`, your other notes say `kairos_vps_network`. Use whichever your database `docker-compose` actually declares (`docker network ls` on the VPS).
- The VPS database stack runs from its own clone of the database repo; the bot never needs those files.
- If the bot repo is private, the VPS needs read access to it (a deploy key).

**Done when:** the container runs on the VPS, `/start` answers, a tracked wallet's trade alerts arrive, and `docker compose restart bot` loses nothing.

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

- [ ] A stranger gets "You are not authorized to use it." for messages and button presses
- [ ] 5-wallet limit for `user`, 12 for `team`; changing a limit is a one-row `UPDATE`
- [ ] Tracking a wallet never replays its history
- [ ] A new trade reaches every tracker once (rare duplicate after a crash accepted)
- [ ] `/positions` matches Polymarket's own view and is cached
- [ ] `SELECT * FROM telegram.v_user_wallets` shows usernames next to wallets
- [ ] Bot survives a 2-minute network loss and a container restart
- [ ] No secrets in either git repo
- [ ] Runs on the VPS through PgBouncer, with the laptop off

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
| 2 | 01 db contract and migrations (database repo) | M |
| 3 | 02 db layer | M |
| 4 | 03 whitelist and /start | S |
| 5 | 04 wallet commands | M |
| 6 | 05 client and probe | M |
| 7 | 06 trade detector | L |
| 8 | 07 alert dispatcher | M |
| 9 | 08 positions | M |
| 10 | 09 settings and admin | S |
| 11 | 10 reliability | M |
| 12 | 11 deploy | M |
| 13 | 12 on-chain source (optional) | L |
| later | 13 add the database submodule (after PostgreSQL is finished) | S |

The alert tables in change 01 are the only database work the bot needs before v1.0. You can run changes 03 and 05 in parallel on different branches, because neither depends on the other. Everything else is sequential.
