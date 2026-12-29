# database-access Specification

## Purpose

Limits what the bot's database login can do, so that a bug or a leaked password cannot change or destroy the table structure.

## Requirements

### Requirement: Bot login can read and write rows
The bot login (named by `BOT_DB_USER`; `usr_telegram_bot` on the VPS) SHALL be able to select, insert, update and delete rows in every table of schema `telegram_bot` and use its sequences, including tables created later by the role that ran the role script.

#### Scenario: Normal use
- **WHEN** the bot login inserts, reads, updates and deletes a user
- **THEN** each statement succeeds

#### Scenario: Future table
- **WHEN** the owner creates a new table in the schema
- **THEN** the bot login can read and write it without a further grant

### Requirement: Bot login cannot change the structure
The bot login SHALL NOT own the schema or its tables, and SHALL NOT be able to create, alter, drop or truncate tables there. The schema owner is the user that runs the init scripts (`POSTGRES_USER` in the container).

#### Scenario: Structure changes refused
- **WHEN** the bot login tries to create, alter, drop or truncate a table
- **THEN** the database refuses with a permission error
