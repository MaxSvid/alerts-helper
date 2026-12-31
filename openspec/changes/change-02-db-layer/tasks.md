# Tasks

The developer writes the code and tests; Claude explains each concept first and reviews after. Before calling a group done: `uv run ruff check .`, `uv run ruff format --check .` and `uv run pytest` are green. Stop after each group for the developer to commit. Start the database with `docker compose -f postgres/docker-compose.test.yml up -d --wait`.

## 1. Database and startup

- [x] 1.1 Add `src/polypings/db/__init__.py` and `db/database.py` with `Database` (`open`, `close`, `connection`; design 1); verify `uv run python -c "from polypings.db.database import Database"` exits 0
- [x] 1.2 `main.py`: async run that opens and closes the pool, selector loop (design 2, 3); verify `uv run python main.py` exits 0 with the database up, and with it stopped exits 1 within about 10 s with a clear message and no traceback or password

## 2. UserRepository and async test setup

- [x] 2.1 `tests/db/conftest.py`: selector loop factory hook, an async `database` fixture built from `postgres/.env` only, and cleanup of the fake rows before and after (design 3, 9); verify with one async test that runs `SELECT 1` through the pool
- [x] 2.2 `db/repositories/users.py` with `UserRepository.upsert(telegram_id, username)`; verify tests: a new user is stored, a second save updates the username (also to none) and leaves one row

## 3. WalletRepository.add

- [x] 3.1 Label normalising function; verify tests for tabs, line breaks, padding, blank and none
- [x] 3.2 `db/repositories/wallets.py` with `add` (design 4 to 7); verify tests: `added`, shared wallet stored once, `duplicate`, `limit`, `duplicate` at the limit, team and regular limits differ, `label_taken` in another letter case leaves nothing stored, unknown user raises

## 4. Remove, list, parallel adds

- [x] 4.1 `remove` and `list_for_user`; verify tests: `removed`, `not_tracked`, the other follower keeps a shared wallet, each user sees only their own, oldest first
- [x] 4.2 Parallel-add test with 8 connections opened first; verify exactly the limit succeed, and that the test fails with `FOR UPDATE` removed (then restore it)

## 5. CI, example file, plan

- [ ] 5.1 Make database tests fail instead of skip when `REQUIRE_TEST_DB` is set (design 10); verify with the database stopped: skipped without the variable, failed with it
- [ ] 5.2 `db-test` job in `.github/workflows/ci.yml`: write `postgres/.env` with throwaway values, `up -d --wait`, `uv run pytest tests/db` with `REQUIRE_TEST_DB=1`; verify both test jobs are green on the pull request
- [ ] 5.3 `.env.example`: `DB_PORT=55432`; verify `uv run pytest tests/test_config.py` passes
- [ ] 5.4 `docs/PLAN.md`: change 02 gets the new `add` order (no `ON CONFLICT` on the follow) and drops the watched-addresses list; change 06 gains that query with the `blocked_at` filter; verify by reading the diff

## Workflow follow-up

- Run the `code-review` and `code-explainer` skills, then archive the change.
