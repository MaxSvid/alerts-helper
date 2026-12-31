# Database contract

The names the bot's SQL may use. Built by `postgres/init/01_roles.sql` and `postgres/init/02_tables.sql`; the reasons are in `db-design.md`. If this file and the SQL differ, the SQL is right: fix this file.

There is no live database yet. The VPS database will be rebuilt from `postgres/init/` on `postgres:18`. Schema: **`telegram_bot`**.

## Tables

### `bot_users`: one row per Telegram user

| Column | Type | Null | Default | Meaning |
|---|---|---|---|---|
| `telegram_id` | `bigint` | no | | Telegram user ID, also the chat ID for alerts. Above 0. |
| `username` | `text` | yes | | Telegram username without `@`, 1-64 characters. |
| `created_at` | `timestamptz` | no | `now()` | When the user was first stored. |

### `wallets`: one row per address, shared by all followers

| Column | Type | Null | Default | Meaning |
|---|---|---|---|---|
| `id` | `bigint` | no | identity (always) | Internal key, sequence `wallets_id_seq`. |
| `address` | `text` | no | | `0x` and 40 lowercase hex characters. |
| `polymarket_name` | `text` | yes | | Public Polymarket profile name, 1-100 characters. Nothing fills it yet. |
| `created_at` | `timestamptz` | no | `now()` | When the wallet was first stored. |

Rows with no followers are kept.

### `tracked_wallets`: who follows which wallet

| Column | Type | Null | Default | Meaning |
|---|---|---|---|---|
| `telegram_id` | `bigint` | no | | The follower, from `bot_users`. |
| `wallet_id` | `bigint` | no | | The followed wallet, from `wallets`. |
| `label` | `text` | yes | | The user's own name for the wallet: 1-64 characters, no leading or trailing spaces. |
| `created_at` | `timestamptz` | no | `now()` | When the user started following. |

The database only trims spaces, so the bot must save `" ".join(label.split()) or None` (change 02).

## Constraints and indexes

The database reports these names when it rejects data, so the bot can choose a reply.

| Name | Table | Rule |
|---|---|---|
| `bot_users_pkey` | `bot_users` | primary key `telegram_id` |
| `bot_users_telegram_id_positive` | `bot_users` | `telegram_id > 0` |
| `bot_users_username_length` | `bot_users` | NULL or 1-64 characters |
| `wallets_pkey` | `wallets` | primary key `id` |
| `wallets_address_unique` | `wallets` | unique `address` |
| `wallets_address_format` | `wallets` | `^0x[0-9a-f]{40}$` |
| `wallets_polymarket_name_length` | `wallets` | NULL or 1-100 characters |
| `tracked_wallets_pkey` | `tracked_wallets` | primary key `(telegram_id, wallet_id)` |
| `tracked_wallets_user_fk` | `tracked_wallets` | `telegram_id` to `bot_users`, `ON DELETE CASCADE` |
| `tracked_wallets_wallet_fk` | `tracked_wallets` | `wallet_id` to `wallets`, `ON DELETE RESTRICT` |
| `tracked_wallets_label_format` | `tracked_wallets` | NULL, or trimmed and 1-64 characters |
| `tracked_wallets_label_unique` | `tracked_wallets` | unique index `(telegram_id, lower(label))` |
| `tracked_wallets_wallet_id_idx` | `tracked_wallets` | plain index `wallet_id` |

## Roles and privileges

| Role | Who | Rights |
|---|---|---|
| Owner | the user that runs `postgres/init/` (`POSTGRES_USER` in Docker, a superuser there) | owns schema `telegram_bot` and everything in it |
| Bot | `BOT_DB_USER` (`usr_telegram_bot`) | `LOGIN`; default `search_path = telegram_bot`; the rights below |

The bot has:
- `USAGE` on schema `telegram_bot`
- `SELECT`, `INSERT`, `UPDATE`, `DELETE` on its tables
- `USAGE`, `SELECT` on its sequences
- the same on tables and sequences created later (default privileges)

It cannot create, alter, drop or truncate tables there. Default privileges apply only to objects created by the role that ran `01_roles.sql`, so run later table changes as that role.

## Changing the tables

The local Docker database keeps its data in a named volume and runs `postgres/init/` only when that volume is empty. After editing `postgres/init/`, rebuild it with `docker compose -f postgres/docker-compose.test.yml down -v`, then `up -d --wait`. This deletes the local data.

The scripts can run twice, but `IF NOT EXISTS` skips a table that already exists and an existing role keeps its password. Once the VPS holds data, a change needs a migration.

## Database repo follow-up

Not part of change 01a. The database repo (compared at commit `690f684`) creates `telegram_bot` owned by the bot login, and its table SQL does not run. It should rebuild the VPS database on `postgres:18` from `postgres/init/`, run as one admin role that owns schema `telegram_bot`, with `BOT_DB_USER=usr_telegram_bot` and `BOT_DB_PASSWORD` passed to the container.
