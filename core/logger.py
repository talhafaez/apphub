"""Centralized logging configuration for AppHub."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def get_log_path() -> Path:
    """Return the path to the AppHub log file."""
    log_dir = Path.home() / ".local" / "share" / "apphub"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir / "apphub.log"


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure root AppHub logger with file and stream handlers."""
    logger = logging.getLogger("apphub")
    if logger.handlers:
        return logger

    logger.setLevel(level)
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    try:
        file_handler = RotatingFileHandler(
            get_log_path(), maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8"
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except OSError:
        # Fall back to stream-only logging if home directory is not writable.
        pass

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)
    return logger


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the apphub namespace."""
    setup_logging()
    return logging.getLogger(f"apphub.{name}")
