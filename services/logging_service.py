"""One log file for the whole application."""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Optional

import config

_FORMATTER = logging.Formatter(
    "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


class LoggingService:
    """Application-wide logger factory (singleton-style)."""

    _logger: Optional[logging.Logger] = None

    @classmethod
    def setup(cls, log_dir: Optional[Path] = None) -> logging.Logger:
        """Initialize the central logger with file and console handlers."""
        if cls._logger is not None:
            return cls._logger

        log_dir = Path(log_dir or config.LOGS_DIR)
        log_dir.mkdir(parents=True, exist_ok=True)

        logger = logging.getLogger(config.BRAND)
        logger.setLevel(logging.DEBUG)
        logger.handlers.clear()

        file_handler = logging.FileHandler(
            log_dir / config.LOG_FILENAME, encoding="utf-8"
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(_FORMATTER)
        logger.addHandler(file_handler)

        if sys.stderr is None:  # windowed EXE
            cls._logger = logger
            return logger
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(_FORMATTER)
        logger.addHandler(console_handler)

        cls._logger = logger
        return logger

    @classmethod
    def get_logger(cls) -> logging.Logger:
        """Return the central logger, configuring it on first use."""
        return cls._logger if cls._logger is not None else cls.setup()
