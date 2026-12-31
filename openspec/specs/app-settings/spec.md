# app-settings Specification

## Purpose

Defines how the bot reads its configuration from the environment and `.env`, fails early with a clear message when something required is missing, and never exposes secrets when settings are printed or logged.

## Requirements

### Requirement: Required settings must be present
The bot SHALL refuse to start when any of `BOT_TOKEN`, `TEAM_USER_IDS`, `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` or `DB_PASSWORD` is missing or empty, and the error SHALL name every missing variable.

#### Scenario: One variable missing
- **WHEN** `BOT_TOKEN` is not set and all other required variables are set
- **THEN** startup fails with an error message that names `BOT_TOKEN`

#### Scenario: Several variables missing
- **WHEN** `DB_HOST` and `DB_PASSWORD` are both missing
- **THEN** the single error message names both

### Requirement: Optional settings have defaults
The bot SHALL use `POLL_SECONDS` = 5, `PM_BASE_URL` = `https://data-api.polymarket.com/v2` and `MAX_WALLETS_PER_USER` = 8 and `TEAM_MAX_WALLETS` = 15 when those variables are not set.

#### Scenario: Defaults applied
- **WHEN** only the required variables are set
- **THEN** the loaded settings have the four default values

#### Scenario: Override from the environment
- **WHEN** `MAX_WALLETS_PER_USER` is set to `8`
- **THEN** the loaded settings use 8

### Requirement: Team IDs are parsed into numeric IDs
`TEAM_USER_IDS` SHALL be read as a comma-separated list of integers and exposed as a set of integers; a value that is not a list of integers SHALL be rejected at startup with a clear message. The bot is open to everyone: this list only decides who gets the higher wallet limit.

#### Scenario: Valid list
- **WHEN** `TEAM_USER_IDS` is `111, 222`
- **THEN** the settings contain exactly the IDs 111 and 222

#### Scenario: Invalid entry
- **WHEN** `TEAM_USER_IDS` is `111,abc`
- **THEN** startup fails with an error that names `TEAM_USER_IDS`

### Requirement: Wallet limit depends on team membership
`Settings.wallet_limit(telegram_id)` SHALL return `TEAM_MAX_WALLETS` for an ID in `TEAM_USER_IDS` and `MAX_WALLETS_PER_USER` for any other ID.

#### Scenario: Team member
- **WHEN** the ID is in `TEAM_USER_IDS` and `TEAM_MAX_WALLETS` is 15
- **THEN** `wallet_limit` returns 15

#### Scenario: Everyone else
- **WHEN** the ID is not in `TEAM_USER_IDS` and `MAX_WALLETS_PER_USER` is 8
- **THEN** `wallet_limit` returns 8

### Requirement: Secrets never appear in printed settings
The bot token and the database password SHALL NOT appear in the text produced when the settings are printed or logged.

#### Scenario: Printing the settings
- **WHEN** the settings are converted to text with a bot token of `SECRET-TOKEN` and a password of `SECRET-PASS`
- **THEN** neither string appears in the text, while non-secret values such as the database host do

### Requirement: Example file matches the settings
`.env.example` SHALL list every setting the bot reads, with empty values for secrets and `DB_USER`. It SHALL also list `BOT_USERNAME` and `ADMIN_CONTACT`, reserved for later features, holding only placeholders; the bot does not read them yet. It SHALL list no other setting that nothing reads.

#### Scenario: No unused entries
- **WHEN** `.env.example` is compared with the settings the bot reads
- **THEN** every setting read is listed, and the only extra names are `BOT_USERNAME` and `ADMIN_CONTACT`

#### Scenario: Optional settings left empty
- **WHEN** the optional settings are empty, as in the example file, and the required ones are set
- **THEN** the bot uses their defaults

### Requirement: Startup reports whether it can run
Running the entry script SHALL exit successfully and log the database host and port when the configuration is valid and the database can be reached. It SHALL NOT print the settings.

#### Scenario: Valid configuration
- **WHEN** `main.py` runs with a complete `.env` and a reachable database
- **THEN** it logs that it connected and exits with code 0

#### Scenario: Invalid configuration
- **WHEN** `main.py` runs with a required variable missing
- **THEN** it exits with a non-zero code and prints the missing-variable message instead of a stack trace
