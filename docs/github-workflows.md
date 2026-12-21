# GitHub workflows and repository rules

How PolyPings is checked automatically, what each check does, and what to do when one fails.

## Overview

| What | Runs when | Defined in | Blocks merging? |
|---|---|---|---|
| **CI / lint** | Every PR, every push to `main` | `.github/workflows/ci.yml` | Yes |
| **CI / test** | Every PR, every push to `main` | `.github/workflows/ci.yml` | Yes |
| **Dependabot version updates** | Weekly | `.github/dependabot.yml` | No (opens PRs) |
| **Dependabot security updates** | When a vulnerability is published | Repo settings | No (opens PRs) |
| **CodeQL** (security scan) | PRs, pushes to `main`, weekly | Repo settings (default setup) | No (reports alerts) |
| **Secret scanning + push protection** | Every push | Repo settings | **Blocks the push itself** |

## The normal flow

```
branch → commits → push → open PR → CI runs (lint + test)
       → review + approval → merge (merge commit) → CI runs again on main
```

`main` is protected: nobody can push to it directly or force-push it. Everything reaches `main` through a pull request.

## CI workflow (`.github/workflows/ci.yml`)

### Triggers
- `pull_request`: every PR, and every new push to a PR's branch.
- `push` to `main`: re-checks the combined result after each merge.

### Security settings
- `permissions: contents: read`: the workflow can only **read** the repo. It can't push code or change settings.
- No secrets are used. Tests run with fake values and never connect to Telegram or the database.

### Concurrency
If you push again while CI is still running on the same branch, the old run is cancelled. Only the latest code matters.

### Jobs
Two jobs run **in parallel**, each on a fresh Ubuntu machine, with a 10-minute timeout:

| Job | Steps | Checks |
|---|---|---|
| `lint` | `uv sync --locked` → `ruff check .` → `ruff format --check .` | Code problems and formatting |
| `test` | `uv sync --locked` → `pytest -v` | Behaviour |

Shared setup steps:
- `actions/checkout`: downloads the repo.
- `astral-sh/setup-uv`: installs uv and Python 3.13, with a package cache for faster runs.
- `uv sync --locked`: installs exactly what `uv.lock` says, and **fails if `uv.lock` doesn't match `pyproject.toml`**.

Ruff only checks our Python code. `.claude`, `openspec` and `docs` are excluded in `pyproject.toml`.

### Run the same checks locally before pushing

```powershell
uv run ruff check .
uv run ruff format .
uv run pytest
```

If these pass on your machine, CI will pass on GitHub.

## When CI fails

Open the PR, click **Details** next to the red check, and expand the failed step.

| Failed step | Typical cause | Fix |
|---|---|---|
| `uv sync --locked` | Dependency added to `pyproject.toml` but `uv.lock` not committed | Run `uv lock` (or `uv sync`) locally, then commit `uv.lock` |
| `ruff check .` | Code problem (unused import, undefined name, …) | `uv run ruff check . --fix`, then fix anything left by hand |
| `ruff format --check .` | Code not formatted | `uv run ruff format .`, then commit |
| `pytest -v` | A test failed | Run `uv run pytest -v` locally, read the failure, fix the code (or the test, if the behaviour change was intended) |

Push the fix to the same branch. CI re-runs automatically.

**Never** "fix" CI by loosening a Ruff rule, deleting a test or editing the workflow without agreeing it with the team first.

## Branch protection (`main` ruleset)

| Rule | Effect |
|---|---|
| Pull request required | No direct pushes to `main` |
| 1 approval required | The other team member must approve. You can't approve your own PR |
| Stale approvals dismissed | Pushing new commits after approval needs a fresh approval |
| Conversations resolved | All review comments must be resolved before merging |
| `lint` and `test` must pass | Red CI blocks the merge button |
| Branch must be up to date | If `main` moved on, click **Update branch** and let CI run again |
| Force pushes and deletion blocked | `main`'s history can't be rewritten or deleted |
| Merge method: merge commit | Keeps every commit (and co-author credit) |

## Pull request template

Every new PR opens with these sections (`.github/pull_request_template.md`):
- **What**: the change in one or two sentences.
- **Why**: the reason.
- **OpenSpec change**: the `openspec/changes/...` folder, or "none (tooling)".
- **Tested**: tick the boxes for what you ran locally.
- **Follow-ups**: anything deliberately left for later.

The PR title and description become the merge commit message, so they end up in `git log` on `main`.

## Dependabot (`.github/dependabot.yml`)

- **Version updates**: once a week, one grouped PR for Python packages (`uv`) and one for GitHub Actions.
- **Security updates**: a PR whenever a dependency has a known vulnerability.

How to handle a Dependabot PR:
1. Wait for `lint` and `test`.
2. Green: read the release notes for anything major (a new major version), approve and merge.
3. Red: the update broke something. Fix it on the Dependabot branch, or close the PR and note it as a follow-up.

## Security features (repo settings)

- **CodeQL** scans the Python code for security bugs. Alerts: **Security and quality → Code scanning**.
- **Secret scanning with push protection** blocks a push that contains something that looks like a secret (for example a Telegram bot token).
  - If your push is blocked: remove the secret from the commit (`git commit --amend`, or rewrite the commits), keep it in `.env` only, and **rotate the secret** if it was ever pushed anywhere.
  - Don't click "allow" to bypass it unless it's a confirmed false positive.
- **Dependabot alerts and malware alerts** warn about vulnerable or malicious dependencies.

## Changing workflows

- Workflow and config changes (`.github/`, the Ruff/pytest settings in `pyproject.toml`) go through a normal PR and need the other person's approval.
- Test a workflow change on its own branch. The PR shows the new workflow running before it reaches `main`.
- When `ci.yml` or the ruleset changes, update this document in the same PR.