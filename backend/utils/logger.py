"""
Centralized Logger - Configurable logging for the entire application.

All modules should use `get_logger(__name__)` to obtain a logger instance.
Logs are written to both console and a rotating file (Rule 14).
"""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

from backend.config.settings import settings


# Track whether root logging has been configured
_logging_configured: bool = False


def setup_logging() -> None:
    """
    Configure the root logger with console and file handlers.

    This function should be called once at application startup.
    Subsequent calls are no-ops to prevent duplicate handlers.
    """
    global _logging_configured
    if _logging_configured:
        return

    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    # Ensure log directory exists
    log_dir = Path(settings.LOG_DIR)
    log_dir.mkdir(parents=True, exist_ok=True)

    # Root logger configuration
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    # Log format
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler - outputs to stdout
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    # File handler - rotating log file (10 MB max, keep 5 backups)
    log_file = log_dir / "app.log"
    file_handler = RotatingFileHandler(
        filename=str(log_file),
        maxBytes=10 * 1024 * 1024,  # 10 MB
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    _logging_configured = True

    root_logger.info("Logging initialized — level=%s, file=%s", settings.LOG_LEVEL, log_file)


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """
    Get a named logger instance.

    Args:
        name: Logger name, typically __name__ of the calling module.

    Returns:
        A configured logging.Logger instance.

    Example:
        >>> from backend.utils.logger import get_logger
        >>> logger = get_logger(__name__)
        >>> logger.info("Service started")
    """
    # Ensure logging is configured before returning any logger
    setup_logging()
    return logging.getLogger(name)
