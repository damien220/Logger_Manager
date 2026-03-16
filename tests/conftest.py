"""Shared fixtures for logger_pkg tests."""

import logging
import pytest

from logger_pkg.context import clear_context


@pytest.fixture(autouse=True)
def _clean_logging():
    """Reset logging state between tests."""
    # Clear context vars
    clear_context()

    # Reset root logger
    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(logging.WARNING)

    # Reset named test loggers
    for name in list(logging.Logger.manager.loggerDict):
        if name.startswith("test"):
            logger = logging.getLogger(name)
            logger.handlers.clear()
            logger.setLevel(logging.NOTSET)
            logger.propagate = True

    yield

    clear_context()
