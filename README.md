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
docker compose -f postgres/docker-compose.test.yml config
```

See this [psql tutorial and cheat sheet](https://tomcam.github.io/postgres/)

### Connect with psql

```powershell
# As the owner (superuser): create or inspect tables
docker exec -it polypings_test_db psql -U test_owner -d polypings_test

# As the bot: only row rights in schema telegram_bot
docker exec -it polypings_test_db psql -U usr_telegram_bot -d polypings_test
```