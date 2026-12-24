"""ExtractorX. Usage: python main.py [document or folder ...]"""

from __future__ import annotations

import sys
import traceback

import config
from services.logging_service import LoggingService


def main() -> int:
    """Initialize configuration, logging, and launch the desktop GUI."""
    config.ensure_app_directories()
    config.Translator.load()
    logger = LoggingService.setup(config.LOGS_DIR)

    try:
        from gui.app import run

        return run(sys.argv)
    except Exception as exc:
        logger.critical("Fatal error: %s\n%s", exc, traceback.format_exc())
        return 1


if __name__ == "__main__":
    sys.exit(main())
