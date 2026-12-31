# test-database Specification

## Purpose

Gives developers a local, resettable PostgreSQL with the bot's schema, so database behaviour is tested without touching any real database.

## Requirements

### Requirement: Local disposable database
The project SHALL provide a Docker PostgreSQL 18 reachable only at `127.0.0.1:55432`, which builds the roles and tables by itself when its volume is empty. Its data SHALL be kept in a named Docker volume, so it survives `stop` and `down`; `down -v` removes it. The role and table scripts run only on an empty volume. Its credentials SHALL come from the git-ignored `postgres/.env`, with `postgres/.env.example` committed.

#### Scenario: Fresh start
- **WHEN** a developer starts the test database with an empty volume
- **THEN** the three tables exist without any manual step

#### Scenario: Data kept
- **WHEN** the database holds a wallet and is stopped or taken down, then started again
- **THEN** the wallet is still there

#### Scenario: Reset
- **WHEN** a developer runs `down -v` and starts the database again
- **THEN** the old data is gone and the tables are built from the current scripts

#### Scenario: Not exposed
- **WHEN** the published ports are inspected
- **THEN** only `127.0.0.1:55432` is listed

### Requirement: Scripts can run again
The role and table scripts SHALL run a second time on the same database without errors and without losing rows.

#### Scenario: Second run
- **WHEN** both scripts are run again on a database that holds a user
- **THEN** there is no error and the user is still there

### Requirement: Database tests are safe and optional
Database tests SHALL connect only to the local test database at `127.0.0.1:55432`, read connection values only from `postgres/.env` without changing the process environment, never read the root `.env`, leave no rows behind, and be skipped with a stated reason when `postgres/.env` is missing or that database is not reachable.

#### Scenario: Database not running
- **WHEN** the whole test suite runs without the test database
- **THEN** the database tests are reported as skipped and the other tests pass

#### Scenario: Root settings ignored
- **WHEN** the root `.env` or the process environment points at another database
- **THEN** the database tests still connect only to the local test database

#### Scenario: Repeated runs
- **WHEN** the database tests run twice in a row
- **THEN** both runs pass
