import logging
from shared.config import LOG_LEVEL


def setup_logging(bot_name: str) -> logging.Logger:
    """Configure and return a logger for the given bot."""
    log = logging.getLogger(bot_name)
    log.setLevel(getattr(logging, LOG_LEVEL.upper(), logging.INFO))

    fmt = logging.Formatter(
        f"%(asctime)s [{bot_name}] [%(levelname)s] %(name)s: %(message)s"
    )

    console = logging.StreamHandler()
    console.setFormatter(fmt)
    log.addHandler(console)

    file_handler = logging.FileHandler(f"{bot_name}.log", encoding="utf-8")
    file_handler.setFormatter(fmt)
    log.addHandler(file_handler)

    return log
