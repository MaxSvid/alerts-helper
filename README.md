# PolyPings

Telegram bot that sends alerts when tracked Polymarket wallets trade.

## Run locally

```powershell
uv sync
Copy-Item .env.example .env   # then fill in the values
```

```powershell
uv run python scripts/clean.py --dry-run
```
Running --dry-run first is a good habit. You see the list, and then you run the same command without the flag.
