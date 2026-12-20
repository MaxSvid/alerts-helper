# Design

## Context

See proposal.md for motivation. Current state: `pyproject.toml` has dependencies but no `[build-system]`; `main.py` is a "Hello" stub; `src/` holds only an empty `database/` folder; `.gitignore` contains the toptal "venv" block, whose `[Ss]cripts` line ignores `scripts/`. The project is being renamed from `bot-alerts` to PolyPings: project name `polypings`, import name `polypings`. `.env` is git-ignored and untracked; `.env.example` already exists.

## Goals / Non-Goals

**Goals:**
- `uv sync` installs our package so `import polypings` works from `main.py` and from tests.
- One validated settings object, built once at startup, safe to print.
- Smallest code that satisfies the specs.

**Non-Goals:**
- No `Application` class, no asyncio entry point (later changes).
- No database, Telegram or Polymarket code.
- No `.python-version`, no `.claude/RULES.md`, no git-history rewrite.

## Decisions

**1. Hatchling with an explicit `packages` line.**
`[build-system]` uses `hatchling`, and no `[tool.hatch.build.targets.wheel]` section. Hatchling finds the package from the project name (`polypings` gives `src/polypings`), and project and package names now match, so the explicit `packages` line (needed when the project was `bot-alerts`) is dropped. Alternative considered: keep an explicit `packages` line anyway; rejected as redundant. Alternative: no build system and `pytest` `pythonpath = ["src"]`; rejected because `main.py` at the repo root would still not import `polypings`.

**2. Package name `polypings`, not `kairos_alerts` or `alerts`.**
The user chose the PolyPings name. The docs (`docs/PLAN.md`, `docs/UX_SPEC.md`, `.claude/CLAUDE.md`) are edited so Kairos, `kairos_alerts` and the `alerts` package no longer appear as the project or package name, otherwise later change prompts would create the wrong folder. `docs/PLAN.md` also gets `usr_telegram_bot` in place of `app_telegram_bot`, matching what the database repo really has. Database-side names (`kairos-database`, `kairos_vps_network`, `usr_telegram_bot`, the PostgreSQL-server repo) are not renamed.

**3. `Settings` is a frozen dataclass; the loader is a plain function.**
`load_settings(environ=os.environ)` reads a mapping and returns `Settings`; it never touches `.env` itself. `main.py` calls `python-dotenv`'s `load_dotenv()` first (real environment variables win over `.env`), then `load_settings()`. Tests pass a plain dict, so a developer's real `.env` can never make a "missing variable" test pass by accident. Alternatives considered: pydantic (needs `pydantic-settings` for env loading, an extra dependency); a class with its own loading logic (the project rule says functions for parsing). Secrets use `field(repr=False)`, so the dataclass's built-in `repr` hides them with no masking code.

**4. All errors are collected, then raised once.**
The loader checks every required variable, builds a list of missing names and raises one `SettingsError` (a plain `Exception` subclass) naming all of them. A bad `TEAM_USER_IDS` also raises `SettingsError`. `main.py` catches `SettingsError`, prints the message and exits with code 1, so a missing variable shows a sentence and not a traceback.

**5. Defaults live in code; the example file lists everything.**
`POLL_SECONDS` (5), `PM_BASE_URL`, `MAX_WALLETS_PER_USER` (8) and `TEAM_MAX_WALLETS` (15) have defaults in the loader. `.env.example` still lists them so a new developer sees every knob. `POLL_SECONDS`, `MAX_WALLETS_PER_USER` and `TEAM_MAX_WALLETS` are parsed as ints and a non-integer gives a `SettingsError`. `DB_PORT` is also an int.

**6. Logging is a five-line `basicConfig`.**
`logging_setup.py` has one function that sets level and format. No handlers or files yet.

**7. Verification without a second machine.**
"Works on a clean checkout" is tested by `git clone` into a temp folder, copying a throwaway `.env`, then `uv sync` and `uv run python main.py`. The copy of `.env` is made from `.env.example` with dummy values, never from the real `.env`.

## Risks / Trade-offs

- [Hatchling needs network on first sync] → uv downloads it once and caches it; no runtime dependency is added.
- [Printing settings in `main.py` could leak a secret added later] → any new secret field must use `repr=False`; the settings test asserts the known secrets are absent from `repr`.
- [`uv.lock` changes because the project becomes a package] → expected; commit the regenerated lock.
- [Renaming Kairos / `kairos_alerts` by search-and-replace could hit database-side names that must stay] → the tasks grep for the old names afterwards and check the database names are intact and for any other import path that changed.
- [Old `.env` commit remains in git history] → accepted by the user, since it held placeholders only.
