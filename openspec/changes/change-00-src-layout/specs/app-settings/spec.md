# Spec Delta

## Purpose

Defines how the bot reads its configuration from the environment and `.env`, fails early with a clear message when something required is missing, and never exposes secrets when settings are printed or logged.

## ADDED Requirements

### Requirement: Required settings must be present
The bot SHALL refuse to start when any of `BOT_TOKEN`, `ALLOWED_USER_IDS`, `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` or `DB_PASSWORD` is missing or empty, and the error SHALL name every missing variable.

#### Scenario: One variable missing
- **WHEN** `BOT_TOKEN` is not set and all other required variables are set
- **THEN** startup fails with an error message that names `BOT_TOKEN`

#### Scenario: Several variables missing
- **WHEN** `DB_HOST` and `DB_PASSWORD` are both missing
- **THEN** the single error message names both

### Requirement: Optional settings have defaults
The bot SHALL use `POLL_SECONDS` = 5, `PM_BASE_URL` = `https://data-api.polymarket.com/v2` and `MAX_WALLETS_PER_USER` = 6 when those variables are not set.

#### Scenario: Defaults applied
- **WHEN** only the required variables are set
- **THEN** the loaded settings have the three default values

#### Scenario: Override from the environment
- **WHEN** `MAX_WALLETS_PER_USER` is set to `8`
- **THEN** the loaded settings use 8

### Requirement: Whitelist is parsed into numeric IDs
`ALLOWED_USER_IDS` SHALL be read as a comma-separated list of integers and exposed as a set of integers; a value that is not a list of integers SHALL be rejected at startup with a clear message.

#### Scenario: Valid list
- **WHEN** `ALLOWED_USER_IDS` is `111, 222`
- **THEN** the settings contain exactly the IDs 111 and 222

#### Scenario: Invalid entry
- **WHEN** `ALLOWED_USER_IDS` is `111,abc`
- **THEN** startup fails with an error that names `ALLOWED_USER_IDS`

### Requirement: Secrets never appear in printed settings
The bot token and the database password SHALL NOT appear in the text produced when the settings are printed or logged.

#### Scenario: Printing the settings
- **WHEN** the settings are converted to text with a bot token of `SECRET-TOKEN` and a password of `SECRET-PASS`
- **THEN** neither string appears in the text, while non-secret values such as the database host do

### Requirement: Startup shows the loaded settings
Running the entry script SHALL print the loaded non-secret settings and exit successfully when the configuration is valid.

#### Scenario: Valid configuration
- **WHEN** `main.py` runs with a complete `.env`
- **THEN** it prints the settings without secrets and exits with code 0

#### Scenario: Invalid configuration
- **WHEN** `main.py` runs with a required variable missing
- **THEN** it exits with a non-zero code and prints the missing-variable message instead of a stack trace

### Requirement: Example file matches the settings
`.env.example` SHALL list every setting the bot reads, with empty values for secrets, `DB_USER=usr_telegram_bot`, and no settings that nothing reads.

#### Scenario: No unused entries
- **WHEN** `.env.example` is compared with the settings the bot reads
- **THEN** the sets of names are identical and `BOT_USERNAME` is absent
