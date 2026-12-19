# Tasks

Per CLAUDE.md: for every file created, explain in plain language what it does and why before moving on. Never read, print or commit `.env`.

## 1. Packaging and repo hygiene

- [ ] 1.1 Delete the empty `src/database/` folder and create `src/polypings/__init__.py` (empty); verify `src/` contains only `alerts/`
- [ ] 1.2 In `pyproject.toml` rename the project to `polypings`, add `[build-system]` (hatchling) with no `[tool.hatch.build.targets.wheel]` section (see design decision 1), and keep the dependencies unchanged; run `uv sync` and verify it succeeds and `uv.lock` changed only for the project's own entry
- [ ] 1.3 Verify `uv run python -c "import polypings"` exits 0 (spec: package installs with the dependency sync)
- [ ] 1.4 Remove the `[Ss]cripts` line from `.gitignore`; verify `git check-ignore -v scripts/probe_api.py` prints nothing and `git check-ignore -v .env` still names the `.env` rule

## 2. Settings, logging and entry point

- [ ] 2.1 Add `src/polypings/config.py`: frozen `Settings` dataclass (`bot_token` and `db_password` with `field(repr=False)`), `SettingsError`, and `load_settings(environ=os.environ)` that collects all missing required names into one error, parses `ALLOWED_USER_IDS` into a set of ints, and parses `DB_PORT`, `POLL_SECONDS` and `MAX_WALLETS_PER_USER` as ints with the defaults from the spec
- [ ] 2.2 Add `tests/test_config.py` driven by plain dicts, covering: one missing variable, two missing (both named), defaults applied, override of `MAX_WALLETS_PER_USER`, valid and invalid `ALLOWED_USER_IDS`, a non-integer `DB_PORT`, and secrets absent from `repr(settings)`; verify `uv run pytest tests/test_config.py` is green
- [ ] 2.3 Add `src/polypings/logging_setup.py` with one function that configures log level and format; verify by calling it in `main.py` (task 2.5) and seeing a formatted log line
- [ ] 2.4 Update `.env.example`: remove `BOT_USERNAME`, set `DB_USER=usr_telegram_bot`, keep every other variable the settings read; verify the set of names in `.env.example` equals the set of names `load_settings` reads (compare by eye or a one-line script, and add the check to `tests/test_config.py` if it is a few lines)
- [ ] 2.5 Replace `main.py`: call `load_dotenv()`, set up logging, call `load_settings()`, print the settings; on `SettingsError` print the message and exit with code 1 (no traceback); verify `uv run python main.py` prints settings without the token or password, and that removing a required variable gives exit code 1 and a message naming it

## 3. Documentation

- [ ] 3.1 In `docs/PLAN.md` replace every Kairos / `kairos_alerts` / `alerts`-package reference with PolyPings / `polypings` (section 5 layout, the change 00 prompt and task list), and in `docs/UX_SPEC.md` do the same (including the two `src/kairos_alerts/bot/` paths, lines 65 and 121); keep database-side names unchanged (`kairos-database`, `kairos_vps_network`, `usr_telegram_bot`, the PostgreSQL-server repo); in the PLAN.md change 00 prompt and Tasks list also say that only `__init__.py`, `config.py` and `logging_setup.py` are created, and that `.claude/RULES.md` is dropped; verify `grep -niE "kairos_alerts|src/alerts" docs/PLAN.md docs/UX_SPEC.md` prints nothing and the database-side names above are still present
- [ ] 3.2 In `docs/PLAN.md` change the login to `usr_telegram_bot` in decision D3 and in the `.env.example` block of section 7 (leave the two lines that quote what the access doc says, since those describe the other document); verify with `grep -n app_telegram_bot docs/PLAN.md` that only those quoting lines remain
- [ ] 3.3 In `.claude/CLAUDE.md` state the project name PolyPings and package path `src/polypings/`, and update the "Database login" line so it no longer says PLAN.md names `app_telegram_bot`; database names stay unchanged; verify `grep -n "kairos_alerts\|app_telegram_bot\|src/alerts" .claude/CLAUDE.md` shows no stale claim

## 4. Integration check

- [ ] 4.1 Clean-checkout test: `git clone` the repo into a new temp folder outside the project, write a dummy `.env` there from `.env.example` with fake values, run `uv sync` and `uv run python main.py`, and verify it prints the settings with exit code 0 (commit the work on the branch first, since a clone only sees committed files)
- [ ] 4.2 Verify `git ls-files` never lists `.env`, `git status` does not show it, and `uv run pytest` is green for the whole repo
- [ ] 4.3 Run `openspec validate change-00-src-layout --strict` and verify it passes

## Workflow follow-up

- Run the `code-review` and `code-explainer` skills only if the user names them for this change.
- Check PLAN.md's change 00 "Done when" line, then archive the change.
