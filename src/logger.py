"""Logging configuration utilities."""
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

from .config import get_settings


def configure_logging() -> None:
    """Configure application-wide logging handlers."""
    settings = get_settings()
    log_dir = Path(settings.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    log_filename = log_dir / f"instagram_service_{datetime.utcnow():%Y%m%d}.log"

    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    formatter = logging.Formatter(log_format, datefmt="%Y-%m-%d %H:%M:%S")

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))
    console_handler.setFormatter(formatter)

    file_handler = logging.FileHandler(log_filename, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)

    root_logger = logging.getLogger("instagram_service")
    if root_logger.handlers:
        return

    root_logger.setLevel(logging.DEBUG)
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)
    root_logger.propagate = False


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """Return named logger; configure logging on first call."""
    configure_logging()
    return logging.getLogger(name or "instagram_service")
