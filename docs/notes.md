`config.py` - uses frozen=True on the dataclass so settings can't be mutated at runtime, repr=False to keep secrets out of logs, collects all errors before raising SettingsError, removed accepts environ: Mapping[str, str] so it's easy to unit-test with a plain dict.

`logging_setup.py` - httpx logs every HTTP request at INFO. The bot polls every few seconds, so show these libraries only when something goes wrong (WARNING and above).

```powershell
def setup_logging(level: int = logging.INFO) -> None
```

A function, so main.py can call it at the right moment: after loading .env, before anything else logs.
level=logging.INFO is the minimum importance to show. The levels, from least to most important:

## Ruff: linting and formatting

### What Ruff is
- **Linter** (`ruff check`): finds code problems such as unused imports, undefined names and likely bugs.
- **Formatter** (`ruff format`): rewrites code layout (spacing, line breaks, quotes) in one consistent style.
- With a team, the formatter ends style arguments: the tool decides, not people.

### Installing it
```powershell
uv add --dev ruff
```
- `--dev` puts Ruff in the `dev` dependency group in `pyproject.toml`.
- Dev tools are used while **developing** (checking code), not while the bot **runs**.
- The Docker image (change 11) leaves dev tools out, which keeps it smaller.

### Configuration (`pyproject.toml`)
```toml
[tool.ruff]
line-length = 100
target-version = "py313"
extend-exclude = [".claude", "openspec", "docs"]

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP"]
```
- `line-length = 100`: wrap lines longer than 100 characters (the default is 88).
- `target-version = "py313"`: assume Python 3.13 and suggest modern syntax.
- `extend-exclude`: folders Ruff must **not** touch.
  - `extend-` **adds** to Ruff's default skip list (`.venv`, `.git`, …).
  - Plain `exclude =` would **replace** the defaults, and Ruff would start scanning `.venv`.
- `select` chooses which groups of rules to run:

| Code | Name | Catches |
|---|---|---|
| `E` | pycodestyle | Style errors |
| `F` | Pyflakes | Real bugs: unused imports, undefined names, unused variables |
| `I` | isort | Imports not sorted in standard order |
| `B` | flake8-bugbear | Common bug patterns (e.g. mutable default arguments) |
| `UP` | pyupgrade | Old syntax that has a modern Python equivalent |

### Lesson learned: what to exclude
- The first `ruff format .` also reformatted Python code blocks **inside Markdown**:
  - skill docs in `.claude/` (third-party files)
  - code sketches in `docs/PLAN.md`
- Rule: **Ruff should only touch my own Python code**: `src/`, `tests/`, `scripts/`, `main.py`.
- Undo unwanted changes to specific paths:
  ```powershell
  git restore .claude docs/PLAN.md
  ```
  `git restore <path>` resets **uncommitted** changes in those paths to the last commit.

### Everyday commands
```powershell
uv run ruff check .            # list problems, change nothing
uv run ruff check . --fix      # fix what can be fixed safely
uv run ruff format .           # reformat code
uv run ruff format . --check   # report only (this is what CI runs)
uv run pytest -v               # prove nothing broke
```
- Reading `ruff check` output: each line shows **file:line:column**, a **rule code** (e.g. `F401`) and a description.
- `ruff format` changes layout, never behaviour. The tests prove it.
- Review what changed, limited to my code:
  ```powershell
  git diff -- src tests main.py scripts
  ```
  `--` separates options from file paths. Press `q` to leave the pager.

### pytest setting (same file)
```toml
[tool.pytest.ini_options]
asyncio_default_fixture_loop_scope = "function"
```
- Silences the `PytestDeprecationWarning` from pytest-asyncio.
- `"function"`: each async test gets its own fresh event loop (the safe default).
- Each tool reads **only its own `[tool.<name>]` section**. The setting needs its own header line, or pytest never sees it.
- Check it worked: the `asyncio:` line in the pytest output shows `asyncio_default_fixture_loop_scope=function`, not `None`.

### How it connects to CI
- CI (`.github/workflows/ci.yml`) runs `ruff check .`, `ruff format --check .` and `pytest` on every PR.
- If all three pass locally, the `lint` and `test` checks will pass on GitHub.

`database.py`
Without wait=True, open() only starts connecting in the background and returns immediately, without waiting to see whether it worked. So:

open() "succeeds" at once,
your code logs "connected to the database", which is now false,
it returns 0: success,
then close() stops the pool, possibly with a warning about the failed background attempt.

The program claims success while the database was never reachable. That's what wait=True prevents. Without it, in the real bot, you'd only find out on the first Telegram command that touches the database, much later and far more confusing.

## Follow-ups from change 02 review
- Before deployment: add `check=AsyncConnectionPool.check_connection` to the pool in `database.py`, so dead connections after a database restart are replaced.
- Add a test: removing the last follower keeps the `wallets` row (design rule: wallet rows are kept).
