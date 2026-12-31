SET search_path = telegram_bot;

CREATE TABLE IF NOT EXISTS bot_users (
    telegram_id bigint PRIMARY KEY,
    username text,
    created_at timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT bot_users_telegram_id_positive CHECK (telegram_id > 0),
    CONSTRAINT bot_users_username_length CHECK (username IS NULL OR char_length(username) BETWEEN 1 AND 64)
);

CREATE TABLE IF NOT EXISTS wallets (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    address text NOT NULL,
    polymarket_name text,
    created_at timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT wallets_address_unique UNIQUE (address),
    CONSTRAINT wallets_address_format CHECK (address ~ '^0x[0-9a-f]{40}$'),
    CONSTRAINT wallets_polymarket_name_length
    CHECK (polymarket_name IS NULL OR char_length(polymarket_name) BETWEEN 1 AND 100)
);

CREATE TABLE IF NOT EXISTS tracked_wallets (
    telegram_id bigint NOT NULL,
    wallet_id bigint NOT NULL,
    label text,
    created_at timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT tracked_wallets_pkey PRIMARY KEY (telegram_id, wallet_id),

    CONSTRAINT tracked_wallets_user_fk
    FOREIGN KEY (telegram_id) REFERENCES bot_users (telegram_id) ON DELETE CASCADE,

    CONSTRAINT tracked_wallets_wallet_fk
    FOREIGN KEY (wallet_id) REFERENCES wallets (id) ON DELETE RESTRICT,

    CONSTRAINT tracked_wallets_label_format
    CHECK (label IS NULL OR (label = btrim(label) AND char_length(label) BETWEEN 1 AND 64))
);

-- One label per user, ignoring upper/lower case. Unnamed wallets (NULL) don't clash.
CREATE UNIQUE INDEX IF NOT EXISTS tracked_wallets_label_unique
ON tracked_wallets (telegram_id, lower(label));

-- Fast "who follows this wallet?" for alerts.
CREATE INDEX IF NOT EXISTS tracked_wallets_wallet_id_idx
ON tracked_wallets (wallet_id);