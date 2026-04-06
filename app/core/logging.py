"""
Structured logging configuration for FinTrack API.

All application code should use:
    from app.core.logging import get_logger
    logger = get_logger(__name__)

This ensures consistent formatting across all modules and makes log
output easy to parse in production log aggregators (e.g. Datadog, CloudWatch).
"""

import logging
import sys
from app.core.config import get_settings

settings = get_settings()

_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_LOG_LEVEL = logging.DEBUG if settings.APP_ENV == "development" else logging.INFO


def _configure_root_logger() -> None:
    """Configure the root logger once at import time."""
    root = logging.getLogger()
    if root.handlers:
        # Already configured (e.g. pytest sets up its own handler)
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(_LOG_FORMAT))
    root.setLevel(_LOG_LEVEL)
    root.addHandler(handler)
    # Silence SQLAlchemy echo in production (still controlled by engine echo= flag too)
    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.INFO if settings.APP_ENV == "development" else logging.WARNING
    )


_configure_root_logger()


def get_logger(name: str) -> logging.Logger:
    """Return a named logger — use ``__name__`` as the argument."""
    return logging.getLogger(name)
