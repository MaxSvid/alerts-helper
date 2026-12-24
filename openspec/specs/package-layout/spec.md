# package-layout Specification

## Purpose

Defines how the bot's own code is installed and imported, so that every later change can rely on a working `polypings` package after a plain dependency sync.

## Requirements

### Requirement: Package installs with the dependency sync
The project SHALL install its own code under the import name `polypings` when the dependencies are synced, with no extra install step.

#### Scenario: Import after sync
- **WHEN** a developer runs the dependency sync in a fresh checkout and then imports `polypings`
- **THEN** the import succeeds

#### Scenario: Import from the entry script
- **WHEN** the entry script `main.py` at the repo root runs
- **THEN** it can import code from the `polypings` package

### Requirement: No empty placeholder modules
The package SHALL contain only the modules this change delivers; folders for later features SHALL be created by the change that first needs them.

#### Scenario: Package contents after this change
- **WHEN** the repository is inspected after this change
- **THEN** `src/polypings/` holds only the package marker, the settings module and the logging module, and the stray `src/database/` folder is gone

### Requirement: Scripts folder is not git-ignored
The repository SHALL NOT ignore a top-level `scripts/` folder, so one-off tools such as the API probe can be committed.

#### Scenario: Probe script is trackable
- **WHEN** git is asked whether `scripts/probe_api.py` is ignored
- **THEN** it reports that the path is not ignored
