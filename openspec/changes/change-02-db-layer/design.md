# Design

## Context

See proposal.md. The schema and constraint names are in `docs/db-contract.md`. `tests/db` has sync fixtures that roll everything back. Installed: psycopg 3.3.10, psycopg-pool 3.3.4, pytest-asyncio 1.5.0. The developer's data lives in the same local database the tests use. The developer writes all the code; Claude explains and reviews.

## Goals / Non-Goals

**Goals:** the smallest layer changes 03 and 04 can call.

**Non-Goals:** no base repository class, no ORM or query builder, no result enum, no retry logic.

## Decisions

1. **`Database` wraps one `AsyncConnectionPool`**: built from `Settings`, `open=False`, `min_size=1`, `max_size=8`, `row_factory=dict_row`, connection values passed as keyword arguments (no hand-built connection string). `open()` calls `pool.open(wait=True, timeout=10)`: without `wait` the call returns at once and a wrong password would surface only at the first query. `connection()` returns `pool.connection()`.
2. **`main.py` turns `PoolTimeout` into a message and exit code 1**, and closes the pool in all cases.
3. **Selector event loop on every platform.** Async psycopg refuses `ProactorEventLoop`, the Windows default. `main.py` uses `asyncio.run(..., loop_factory=asyncio.SelectorEventLoop)`; tests do the same with pytest-asyncio's `pytest_asyncio_loop_factories` hook in `tests/db/conftest.py`. Linux uses a selector loop anyway, so a platform check would add a branch and change nothing. Alternative: a global event loop policy, rejected because policies are deprecated.
4. **Repositories take the `Database`**; `WalletRepository` also takes `Settings` and calls `wallet_limit()` itself, so no caller can pass a wrong limit.
5. **`add` is one transaction**, in this order:
   1. `SELECT ... FOR UPDATE` on the user row; no row raises an error (caller bug).
   2. Already followed: `duplicate`.
   3. Count at the limit: `limit`.
   4. Insert the wallet with `ON CONFLICT (address) DO NOTHING`, select its id, insert the follow: `added`.

   A `UniqueViolation` named `tracked_wallets_label_unique` is caught outside the transaction block, so the whole transaction (new wallet row included) rolls back first: `label_taken`. Any other violation is re-raised.

   The follow insert has no `ON CONFLICT`: the user lock already makes the check in step 2 reliable. PLAN.md asks for it, so PLAN.md changes with this change. Alternative: rely on `ON CONFLICT` for `duplicate`, rejected because the limit check comes first and would answer `limit`.
6. **Results are plain strings**, matching the codes in `.claude/CLAUDE.md`.
7. **Label normalising happens inside `add`** (`" ".join(label.split()) or None`), so no caller can skip it.
8. **Watched addresses move to change 06**, which must filter by `blocked_at` from change 03.
9. **Test rows** use fixed Telegram IDs from 9000000001 and addresses starting `0x` + 32 `f`s. The fixture deletes exactly those before and after each test (users first; follows cascade).
10. **"Fail, don't skip"** is switched on by `REQUIRE_TEST_DB=1`, set only in the `db-test` job. GitHub's `CI` variable would also break the existing `test` job, which runs the whole suite without a database.

## Risks / Trade-offs

- [A label over 64 characters or a bad address raises `CheckViolation`; neither has a result code] → change 04 validates both before calling.
- [The parallel test can pass without the lock if the pool has only one connection ready] → open 8 connections in the test before the adds, and check once that it fails without `FOR UPDATE`.
- [`main.py` now needs a running database] → start the test database first; the error message says so.
