# Spec Delta

## REMOVED Requirements

### Requirement: Startup shows the loaded settings
**Reason**: The entry script no longer prints the settings; it reports the database connection instead.
**Migration**: See "Startup reports whether it can run".

## ADDED Requirements

### Requirement: Startup reports whether it can run
Running the entry script SHALL exit successfully and log the database host and port when the configuration is valid and the database can be reached. It SHALL NOT print the settings.

#### Scenario: Valid configuration
- **WHEN** `main.py` runs with a complete `.env` and a reachable database
- **THEN** it logs that it connected and exits with code 0

#### Scenario: Invalid configuration
- **WHEN** `main.py` runs with a required variable missing
- **THEN** it exits with a non-zero code and prints the missing-variable message instead of a stack trace
