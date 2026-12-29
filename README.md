# PolyPings

A Telegram bot that sends alerts when tracked wallets on Polymarket making trades.

## Run locally

```powershell
uv sync
Copy-Item .env.example .env   # then fill in the values
```

```powershell
uv run python scripts/clean.py --dry-run
```
Running --dry-run first is a good habit. You see the list, and then you run the same command without the flag.

Docker compose terminal commands

```powershell
# Check which values Compose reads from db/.env (starts nothing)
docker compose -f db/docker-compose.test.yml config

# Start it and wait until both SQL files have run
docker compose -f db/docker-compose.test.yml up -d

# Status: should show (healthy)
docker compose -f db/docker-compose.test.yml ps

# Startup log, if it isn't healthy
docker compose -f db/docker-compose.test.yml logs

# Stop and wipe everything
docker compose -f db/docker-compose.test.yml down
```

### Connect with psql

```powershell
# As the owner (superuser): create or inspect tables
docker exec -it polypings_test_db psql -U test_owner -d polypings_test

# As the bot: only row rights in schema telegram_bot
docker exec -it polypings_test_db psql -U usr_telegram_bot -d polypings_test
```

Use the usernames from your `db/.env`. Inside psql: `\dt` lists tables,
`\d <table>` shows one, `\pset pager off` stops the scrolling view, and
`\q` quits.