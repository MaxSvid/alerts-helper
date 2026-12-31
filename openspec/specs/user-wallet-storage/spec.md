# user-wallet-storage Specification

## Purpose

Defines what the bot does when it stores a user and when a user follows, unfollows or lists wallets, including the wallet limit and the result of each action.

## Requirements

### Requirement: Storing a user
The bot SHALL create a user by Telegram ID, or update the existing one, so there is one record per ID with the latest username.

#### Scenario: Returning user with a new username
- **WHEN** a stored user is saved again with a different username, or with none
- **THEN** there is still one record and it holds the latest value

### Requirement: Following a wallet
Adding a wallet SHALL record the follow and answer `added`. A wallet followed by several users SHALL be stored once. Adding for a user who is not stored SHALL raise an error, not return a result.

#### Scenario: New follow
- **WHEN** a user below their limit adds a wallet they do not follow
- **THEN** the result is `added`

#### Scenario: Wallet already followed by someone else
- **WHEN** a second user adds the same address
- **THEN** the result is `added` and there is one wallet record

#### Scenario: Unknown user
- **WHEN** a wallet is added for a Telegram ID that was never stored
- **THEN** an error naming the problem is raised and nothing is stored

### Requirement: Already followed wallets
Adding a wallet the user already follows SHALL answer `duplicate`, even when the user is at their limit, and SHALL leave the existing label unchanged.

#### Scenario: Duplicate at the limit
- **WHEN** a user at their limit adds a wallet they already follow
- **THEN** the result is `duplicate`

### Requirement: Wallet limit
A user SHALL NOT follow more wallets than the settings allow for their Telegram ID; an add beyond it SHALL answer `limit` and store nothing, also when several adds arrive at once.

#### Scenario: Over the limit
- **WHEN** a user at their limit adds a new wallet
- **THEN** the result is `limit`

#### Scenario: Team and regular limits
- **WHEN** a team member and another user each follow as many wallets as the regular limit
- **THEN** the team member can add one more and the other cannot

#### Scenario: Parallel adds
- **WHEN** more adds than the limit allows arrive at the same moment for one user
- **THEN** exactly the limit succeed

### Requirement: Labels
Before saving, the bot SHALL collapse every run of whitespace in a label to one space, trim it, and treat a blank label as none. A label the user already uses, in any letter case, SHALL answer `label_taken` and store nothing.

#### Scenario: Messy label
- **WHEN** a label contains tabs, line breaks or surrounding spaces
- **THEN** it is stored with single spaces and no surrounding spaces

#### Scenario: Blank label
- **WHEN** a label is only whitespace
- **THEN** the wallet is stored without a label

#### Scenario: Label in use
- **WHEN** a user with label `Whale` adds another wallet labelled `whale`
- **THEN** the result is `label_taken` and no new wallet or follow is stored

### Requirement: Unfollowing a wallet
Removing a followed wallet SHALL answer `removed` and affect only that user; removing one they do not follow SHALL answer `not_tracked`. The wallet record SHALL be kept.

#### Scenario: Shared wallet
- **WHEN** one of two followers removes a wallet
- **THEN** the other still follows it

#### Scenario: Not followed
- **WHEN** a user removes a wallet they do not follow
- **THEN** the result is `not_tracked`

### Requirement: Listing followed wallets
The bot SHALL list only the given user's wallets, with address and label, oldest follow first.

#### Scenario: Two users
- **WHEN** two users follow different wallets
- **THEN** each list holds only that user's wallets
