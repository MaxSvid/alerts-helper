# Spec Delta

## MODIFIED Requirements

### Requirement: Database tests are safe and optional
Database tests SHALL connect only to `127.0.0.1:55432` with values from `postgres/.env`, never read the root `.env` or change the process environment, and leave none of their rows behind. When `postgres/.env` is missing or the database is unreachable they SHALL be skipped with a reason, unless the run requires the test database, where they SHALL fail.

#### Scenario: Database not running
- **WHEN** the whole test suite runs without the test database
- **THEN** the database tests are reported as skipped and the other tests pass

#### Scenario: Required in CI
- **WHEN** the CI database job runs and the database or its settings are missing
- **THEN** the job fails

#### Scenario: Root settings ignored
- **WHEN** the root `.env` or the process environment points at another database
- **THEN** the database tests still connect only to the local test database

#### Scenario: Repeated runs
- **WHEN** the database tests run twice in a row, even after a run that was interrupted
- **THEN** both runs pass

#### Scenario: Developer data
- **WHEN** the database holds the developer's own users and wallets
- **THEN** the tests neither change nor delete them
