-- Read the bot login from the container's environment (postgres/.env).
\getenv bot_user BOT_DB_USER
\getenv bot_password BOT_DB_PASSWORD

-- Create the bot login, unless it already exists.
SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'bot_user', :'bot_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'bot_user')
\gexec

-- The schema, owned by whoever runs this file (POSTGRES_USER), never the bot.
CREATE SCHEMA IF NOT EXISTS telegram_bot AUTHORIZATION CURRENT_USER;

-- The bot may look inside the schema, but not create anything there.
GRANT USAGE ON SCHEMA telegram_bot TO :"bot_user";

-- Every table and sequence created here later: the bot may read and change rows.
ALTER DEFAULT PRIVILEGES IN SCHEMA telegram_bot
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO :"bot_user";
ALTER DEFAULT PRIVILEGES IN SCHEMA telegram_bot
GRANT USAGE, SELECT ON SEQUENCES TO :"bot_user";

-- Plain names like wallets mean telegram_bot.wallets for the bot.
ALTER ROLE :"bot_user" SET search_path = telegram_bot;