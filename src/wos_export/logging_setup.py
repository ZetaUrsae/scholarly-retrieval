"""Logging configuration for batch export runs."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

LOGGER_NAME = "wos_export"


def get_logger() -> logging.Logger:
    """Return the package logger, configured or not."""
    return logging.getLogger(LOGGER_NAME)


def configure_logging(level: int = logging.INFO, log_file: Path | None = None) -> None:
    """Attach a timestamped console handler and an optional file handler."""
    logger = get_logger()
    logger.setLevel(level)
    logger.handlers.clear()
    logger.propagate = False

    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
