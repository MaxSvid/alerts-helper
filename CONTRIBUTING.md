# Contributing to PolyPings

## Setup

```powershell
uv sync
Copy-Item .env.example .env   # fill in your own values
uv run python main.py         # should print the settings (no secrets)
```

Use your **own test bot** from @BotFather for `BOT_TOKEN`. Never share `.env` or commit it.

## Workflow

- One OpenSpec change = one branch = one pull request. Branch name: `change-NN-<topic>`.
- Plan before code: `/openspec-explore` → `/openspec-propose` → review and commit the proposal → `/openspec-apply-change` → `/openspec-archive-change`.
- `main` is protected: no direct pushes. Everything goes through a pull request.

## Before you push

```powershell
uv run ruff check .
uv run ruff format .
uv run pytest
```

CI runs the same checks (`lint` and `test`). If they pass locally, they will pass on GitHub.

For what each check does and how to fix failures, see [docs/github-workflows.md](docs/github-workflows.md).

## Pull requests

- Fill in the template (What / Why / OpenSpec change / Tested / Follow-ups).
- `lint` and `test` must pass, and the other team member must approve.
- Merge with **Create a merge commit** (squash is disabled, so co-author credit is kept).

## Commits

- Review `git diff` before every commit. Name the files in `git add`; avoid `git add .`.
- Claude Code may commit only `openspec/` and `.claude/`. Code and docs are committed by a person (see `.claude/CLAUDE.md`).

## Dependabot

Dependabot opens grouped update PRs weekly. If CI passes, they are usually safe to merge.