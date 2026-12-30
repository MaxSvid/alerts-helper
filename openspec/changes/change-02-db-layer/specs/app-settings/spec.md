# Spec Delta

## MODIFIED Requirements

### Requirement: Startup shows the loaded settings
Running the entry script SHALL print the loaded non-secret settings and exit successfully when the configuration is valid and the database can be reached.

#### Scenario: Valid configuration
- **WHEN** `main.py` runs with a complete `.env` and a reachable database
- **THEN** it prints the settings without secrets and exits with code 0

#### Scenario: Invalid configuration
- **WHEN** `main.py` runs with a required variable missing
- **THEN** it exits with a non-zero code and prints the missing-variable message instead of a stack trace
