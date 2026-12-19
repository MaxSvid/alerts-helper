# Tasks

Per CLAUDE.md: for every file created, explain in plain language what it does and why before moving on. Never read, print or commit `.env`.

## 1. Packaging and repo hygiene

- [x] 1.1 Delete the empty `src/database/` folder and create `src/polypings/__init__.py` (empty); verify `src/` contains only `alerts/`
- [x] 1.2 In `pyproject.toml` rename the project to `polypings`, add `[build-system]` (hatchling) with no `[tool.hatch.build.targets.wheel]` section (see design decision 1), and keep the dependencies unchanged; run `uv sync` and verify it succeeds and `uv.lock` changed only for the project's own entry
- [x] 1.3 Verify `uv run python -c "import polypings"` exits 0 (spec: package installs with the dependency sync)
- [x] 1.4 Remove the `[Ss]cripts` line from `.gitignore`; verify `git check-ignore -v scripts/probe_api.py` prints nothing and `git check-ignore -v .env` still names the `.env` rule

## 2. Settings, logging and entry point

- [ ] 2.1 Add `src/polypings/config.py`: frozen `Settings` dataclass (`bot_token` and `db_password` with `field(repr=False)`), `SettingsError`, and `load_settings(environ=os.environ)` that collects all missing required names into one error, parses `ALLOWED_USER_IDS` into a set of ints, and parses `DB_PORT`, `POLL_SECONDS` and `MAX_WALLETS_PER_USER` as ints with the defaults from the spec
- [ ] 2.2 Add `tests/test_config.py` driven by plain dicts, covering: one missing variable, two missing (both named), defaults applied, override of `MAX_WALLETS_PER_USER`, valid and invalid `ALLOWED_USER_IDS`, a non-integer `DB_PORT`, and secrets absent from `repr(settings)`; verify `uv run pytest tests/test_config.py` is green
- [ ] 2.3 Add `src/polypings/logging_setup.py` with one function that configures log level and format; verify by calling it in `main.py` (task 2.5) and seeing a formatted log line
- [ ] 2.4 Update `.env.example`: remove `BOT_USERNAME`, set `DB_USER=usr_telegram_bot`, keep every other variable the settings read; verify the set of names in `.env.example` equals the set of names `load_settings` reads (compare by eye or a one-line script, and add the check to `tests/test_config.py` if it is a few lines)
- [ ] 2.5 Replace `main.py`: call `load_dotenv()`, set up logging, call `load_settings()`, print the settings; on `SettingsError` print the message and exit with code 1 (no traceback); verify `uv run python main.py` prints settings without the token or password, and that removing a required variable gives exit code 1 and a message naming it

## 3. Documentation

- [ ] 3.1 Update `docs/PLAN.md` to match the current decisions (and `docs/UX_SPEC.md` for the rename only). Do all of these, then run the grep checks below:
  - Rename: Kairos / `kairos_alerts` / `alerts`-package references become PolyPings / `polypings` (title, section 5 tree, root path, change 00 prompt; in `docs/UX_SPEC.md` the two `src/kairos_alerts/bot/` paths, lines 65 and 121). Keep database-side names (`kairos-database`, schema `telegram`, roles, change 13 repo). Keep the section 6 "Reality check" and the section 3 PROBE row as written, since they quote the access doc.
  - Section 0: replace `/opsx:propose`, `/opsx:apply`, `/opsx:archive` with `/openspec-propose`, `/openspec-apply-change`, `/openspec-archive-change`; add: one git branch per change (`change-NN-<topic>`), merged to `main` through a PR.
  - Section 5: remove "empty `__init__.py` files" and say each change creates its own folders; remove `.python-version` from the tree for now.
  - Section 7: replace the whole change 00 section (heading, prompt, tasks, done-when) with a short pointer to `openspec/changes/change-00-src-layout/` as the source of truth. Keep the `.env.example` sample block (it is edited in 3.2 and for the connection change below).
  - Change 11 notes, network name line: state that the network is `alpha1_vps_network` (explicit `name:` in `production-docker-compose.yaml`) and drop the `alpha1_vps_network` / `kairos_vps_network` comparison. Add a note: inside `alpha1_vps_network`, containers reach Postgres at `dev1_postgres:5432` and PgBouncer at `dev1_pgbouncer:5432` (6432 is only the host-published port), so `DB_HOST=pgbouncer` / `DB_PORT=6432` there is wrong.
  - Connection: say the bot connects directly to PostgreSQL for now and PgBouncer comes later, in section 1, D4, section 6 "Connection rules" and change 11; then grep `PgBouncer|pgbouncer|6432` in the file and make every other hit (section 4 diagram, change 02, `.env.example` sample, MVP checklist) say the same. The direct port is 5432 (the database repo publishes Postgres on `127.0.0.1:${POSTGRES_PORT}:5432` with `POSTGRES_PORT=5432`); use `DB_PORT=5432` in the `.env.example` sample and say PgBouncer (6432) comes later.
  - Verify: `grep -niE "kairos_alerts|src/alerts|/opsx:|\.python-version" docs/PLAN.md docs/UX_SPEC.md` prints nothing, `grep -n "kairos-database" docs/PLAN.md` still hits, and the "Reality check" paragraph is unchanged (`git diff` shows no edit inside it)
- [ ] 3.2 In `docs/PLAN.md` change the login to `usr_telegram_bot` in decision D3 and in the `.env.example` block of section 7 (leave the two lines that quote what the access doc says, since those describe the other document); verify with `grep -n app_telegram_bot docs/PLAN.md` that only those quoting lines remain
- [ ] 3.3 In `.claude/CLAUDE.md` update the "Database login" line so it no longer says PLAN.md names `app_telegram_bot`; database names stay unchanged; verify `grep -n "kairos_alerts\|app_telegram_bot\|src/alerts" .claude/CLAUDE.md` shows no stale claim (the project name, package path and direct-connection edits to this file were already committed before this task)

## 4. Integration check

- [ ] 4.1 Clean-checkout test: `git clone` the repo into a new temp folder outside the project, write a dummy `.env` there from `.env.example` with fake values, run `uv sync` and `uv run python main.py`, and verify it prints the settings with exit code 0 (commit the work on the branch first, since a clone only sees committed files)
- [ ] 4.2 Verify `git ls-files` never lists `.env`, `git status` does not show it, and `uv run pytest` is green for the whole repo
- [ ] 4.3 Run `openspec validate change-00-src-layout --strict` and verify it passes

## Workflow follow-up

- Run the `code-review` and `code-explainer` skills only if the user names them for this change.
- Check PLAN.md's change 00 "Done when" line, then archive the change.
