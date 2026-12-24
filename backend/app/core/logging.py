"""Logging setup shared by backend modules."""

import logging


def configure_logging() -> None:
    """Set a consistent baseline log format."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
