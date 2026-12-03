# SPDX-FileCopyrightText: 2026 Bingda WU
# SPDX-License-Identifier: MIT

"""Fixtures shared by every test module."""

import logging

import pytest


@pytest.fixture(autouse=True)
def _reset_whatsup_logging():
    """cli.main() configures the `whatsup` logger; undo it so tests stay independent."""
    yield
    logger = logging.getLogger("whatsup")
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()
    logger.addHandler(logging.NullHandler())
    logger.setLevel(logging.NOTSET)
