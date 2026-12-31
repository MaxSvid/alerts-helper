# database-connection Specification

## Purpose

Defines how the bot connects to PostgreSQL when it starts, how it fails when the database is unreachable, and that it releases its connections when it stops.

## Requirements

### Requirement: The database is checked at startup
The bot SHALL connect to the database before it reports a successful start, and SHALL give up after about 10 seconds with a message that says the database could not be reached, without a stack trace and without the password.

#### Scenario: Database reachable
- **WHEN** the bot starts and the database accepts the login
- **THEN** startup succeeds

#### Scenario: Database down or login refused
- **WHEN** the database is stopped or the password is wrong
- **THEN** the bot exits with a non-zero code and a clear message within about 10 seconds

### Requirement: Connections are shared and bounded
One bot process SHALL reuse a single set of at most 8 database connections and SHALL close them when it shuts down.

#### Scenario: More work than connections
- **WHEN** more than 8 database operations run at once
- **THEN** the extra ones wait for a free connection and all complete

#### Scenario: Shutdown
- **WHEN** the bot shuts down
- **THEN** it holds no database connections
