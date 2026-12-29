# Spec Delta

## MODIFIED Requirements

### Requirement: Example file matches the settings
`.env.example` SHALL list every setting the bot reads, with empty values for secrets and `DB_USER`. It SHALL also list `BOT_USERNAME` and `ADMIN_CONTACT`, reserved for later features, holding only placeholders; the bot does not read them yet. It SHALL list no other setting that nothing reads.

#### Scenario: No unused entries
- **WHEN** `.env.example` is compared with the settings the bot reads
- **THEN** every setting read is listed, and the only extra names are `BOT_USERNAME` and `ADMIN_CONTACT`

#### Scenario: Optional settings left empty
- **WHEN** the optional settings are empty, as in the example file, and the required ones are set
- **THEN** the bot uses their defaults
