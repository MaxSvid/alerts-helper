# Database design 

Designed step by step; these decisions replace the earlier test database
plan where they differ.

## What the bot does with the database
- /start: upsert the user by Telegram ID (a returning user is updated,
  never duplicated); refresh the username.
- /add: follow a wallet with an optional label; reject duplicates and
  respect the wallet limit.
- /remove: stop following, by label or by address.
- /list: the user's tracked wallets.
- Poller (later change): all wallets with at least one follower.
- Alerts (later change): everyone who follows a given wallet.

## Tables
- bot_users: telegram_id bigint PRIMARY KEY; username text NULL
  (many users have none, stored without @); created_at timestamptz
  NOT NULL DEFAULT now().
- wallets: id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY;
  address text NOT NULL UNIQUE, always lowercase; polymarket_name text
  NULL (1-100 characters when set); created_at.
  Shared: one row per address, whoever follows it.
- tracked_wallets: telegram_id bigint NOT NULL -> bot_users
  ON DELETE CASCADE; wallet_id bigint NOT NULL -> wallets
  ON DELETE RESTRICT; label text NULL (1-64 characters when set);
  created_at. PRIMARY KEY (telegram_id, wallet_id);
  index on wallet_id.

## Decisions and reasons
- Wallets are shared (not one row per user): the poller needs one row
  per address, and per-wallet state (last seen trade) must live in one
  place.
- The table is tracked_wallets, not subscriptions: "subscription" is
  kept for paid plans later.
- telegram_id is the user's primary key (stable, 8 bytes, and it is
  the chat ID needed to send alerts). Accepted trade-off: non-Telegram
  users would need a migration to a surrogate key.
- Wallets keep rows with no followers; the poller skips them.
- The wallet limit (8, or 15 for the team) is enforced in the bot from
  settings, not in the database. The database enforces data integrity:
  uniqueness, valid addresses, no orphan rows.
- Label is optional; NULL means no name. Empty or blank labels are
  rejected.
- polymarket_name is the wallet's public Polymarket profile name, the
  same for every follower. label stays the user's own name.
- There is no live database: the VPS database will be rebuilt from
  postgres/init/ on postgres:18.

## Constraints (lesson 5)
- Address: lowercase only, CHECK '^0x[0-9a-f]{40}$'.
- Label: optional; when set, trimmed and 1-64 characters. Unique per
  user, case-insensitive: unique index on (telegram_id, lower(label)).
  "Trimmed" is btrim, so spaces only; the bot turns tabs and line breaks
  into single spaces before saving (change 02).
- Username: only a 1-64 length check, no format rule (data from
  Telegram, which we don't control).
- telegram_id > 0 (user IDs; negative IDs are group chats).
- Every constraint is named, so the bot can map errors to replies:
  bot_users_pkey, bot_users_telegram_id_positive,
  bot_users_username_length, wallets_pkey, wallets_address_unique,
  wallets_address_format, wallets_polymarket_name_length,
  tracked_wallets_pkey, tracked_wallets_user_fk,
  tracked_wallets_wallet_fk, tracked_wallets_label_format,
  tracked_wallets_label_unique (unique index),
  tracked_wallets_wallet_id_idx (plain index).

## Still to decide
- Inactive users (later, change 03; not part of 01a): add
  bot_users.blocked_at timestamptz NULL. Set it when Telegram sends
  my_chat_member with status "kicked", or when sending a message returns
  403 Forbidden. Clear it on status "member" or /start. The poller only
  polls wallets with at least one follower whose blocked_at is NULL.
- Optional daily clean-up: delete users blocked for 90 days (ON DELETE
  CASCADE removes their tracked_wallets). Wallet rows stay.
