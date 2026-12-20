import logging
import sys

from dotenv import load_dotenv

from polypings.config import SettingsError, load_settings
from polypings.logging_setup import setup_logging


def main() -> int:
    load_dotenv()  # real environment variables win over .env
    setup_logging()
    try:
        settings = load_settings()
    except SettingsError as e:
        print(e)
        return 1
    logging.getLogger(__name__).info("settings loaded")
    print(settings)  # repr hides the token and password
    return 0


if __name__ == "__main__":
    sys.exit(main())
