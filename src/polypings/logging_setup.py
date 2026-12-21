import logging
import sys


def setup_logging(level: int = logging.INFO) -> None:
    """Configure logging once, at startup. Every module then uses logging.getLogger(__name__)."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-8s | %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )

    for noisy_logger in ("httpx", "httpcore"):
        logging.getLogger(noisy_logger).setLevel(logging.WARNING)
