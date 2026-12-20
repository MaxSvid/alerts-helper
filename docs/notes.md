`config.py` - uses frozen=True on the dataclass so settings can't be mutated at runtime, repr=False to keep secrets out of logs, collects all errors before raising SettingsError, removed accepts environ: Mapping[str, str] so it's easy to unit-test with a plain dict.

`logging_setup.py` - httpx logs every HTTP request at INFO. The bot polls every few seconds, so show these libraries only when something goes wrong (WARNING and above).

```powershell
def setup_logging(level: int = logging.INFO) -> None
```

A function, so main.py can call it at the right moment: after loading .env, before anything else logs.
level=logging.INFO is the minimum importance to show. The levels, from least to most important:

`main.py`