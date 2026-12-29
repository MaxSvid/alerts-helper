# bot-data-model Specification

## Purpose

Defines what the database stores about Telegram users, wallets and who follows which wallet, and which bad data the database itself rejects.

## Requirements

### Requirement: One record per Telegram user
The database SHALL identify a user by Telegram ID, hold at most one record per ID, require the ID to be greater than 0, and record when the user was created.

#### Scenario: Same user twice
- **WHEN** a second record with an existing Telegram ID is inserted
- **THEN** the database rejects it, and an upsert can update the existing record instead

#### Scenario: Group or zero ID
- **WHEN** a user with ID 0 or a negative ID is inserted
- **THEN** the database rejects it

### Requirement: Username is optional
A username SHALL be optional and, when set, 1 to 64 characters long, with no other format rule.

#### Scenario: No username
- **WHEN** a user is inserted without a username
- **THEN** the insert succeeds

#### Scenario: Bad length
- **WHEN** a username is empty or 65 characters long
- **THEN** the database rejects it

### Requirement: Wallets are shared and valid
The database SHALL hold one wallet record per address, whoever follows it, and accept only `0x` followed by 40 lowercase hexadecimal characters.

#### Scenario: Invalid address
- **WHEN** an address has uppercase letters, the wrong length, no `0x` prefix or a non-hex character
- **THEN** the database rejects it

#### Scenario: Duplicate address
- **WHEN** an existing address is inserted again
- **THEN** the database rejects it

### Requirement: Polymarket name is optional
A wallet SHALL optionally store its public Polymarket profile name, 1 to 100 characters long when set. It belongs to the wallet, so it is the same for every follower, and is separate from a user's label.

#### Scenario: No profile name
- **WHEN** a wallet is inserted without a Polymarket name
- **THEN** the insert succeeds

#### Scenario: Bad name length
- **WHEN** a Polymarket name is empty or 101 characters long
- **THEN** the database rejects it

### Requirement: A user follows a wallet at most once
The database SHALL record that a user follows a wallet at most once, while allowing many users to follow the same wallet.

#### Scenario: Same wallet twice
- **WHEN** a user follows a wallet they already follow
- **THEN** the database rejects it

#### Scenario: Two followers
- **WHEN** two users follow the same wallet
- **THEN** both succeed, and the followers of that wallet can be listed

### Requirement: Labels are optional and not blank
A label SHALL be optional; when set it MUST be 1 to 64 characters with no leading or trailing spaces. Tabs and line breaks are not checked by the database; the bot normalises them.

#### Scenario: Blank or padded label
- **WHEN** a label is empty, only spaces, or has a leading or trailing space
- **THEN** the database rejects it

#### Scenario: Several unlabelled wallets
- **WHEN** one user follows two wallets without labels
- **THEN** both succeed

### Requirement: Labels are unique per user
One user SHALL NOT have two labels that differ only in letter case or not at all; different users may use the same label.

#### Scenario: Exact duplicate
- **WHEN** a user who has label `Whale` adds another wallet labelled `Whale`
- **THEN** the database rejects it, naming the same rule as for a case-only difference

#### Scenario: Case-only difference
- **WHEN** a user who has label `Whale` adds another wallet labelled `whale`
- **THEN** the database rejects it

#### Scenario: Another user
- **WHEN** a second user uses the label `Whale`
- **THEN** it succeeds

### Requirement: No orphan follow records
A follow record SHALL only refer to an existing user and wallet.

#### Scenario: Unknown user or wallet
- **WHEN** a follow record names a user or wallet that does not exist
- **THEN** the database rejects it

#### Scenario: User deleted
- **WHEN** a user is deleted
- **THEN** their follow records are deleted and the wallets remain

#### Scenario: Followed wallet deleted
- **WHEN** a wallet that someone follows is deleted
- **THEN** the database rejects the delete

### Requirement: Rejections name the broken rule
Every primary key, foreign key, uniqueness and value check SHALL have a fixed name that the database reports when it rejects data, so the bot can choose a reply.

#### Scenario: Error carries the name
- **WHEN** an invalid address is rejected
- **THEN** the error names the address format rule
