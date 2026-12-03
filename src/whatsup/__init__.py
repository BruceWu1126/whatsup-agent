# SPDX-FileCopyrightText: 2026 Bingda WU
# SPDX-License-Identifier: MIT

"""whatsup: ask a local LLM why your machine is slow, with real measurements."""

import logging
from importlib.metadata import PackageNotFoundError, version

try:
    # The version lives only in pyproject.toml; read it from the installed metadata.
    __version__ = version("whatsup-agent")
except PackageNotFoundError:  # running from a source tree that is not installed
    __version__ = "0.0.0+unknown"

# A library must not decide where its logs go. The NullHandler stops Python's
# "last resort" handler from printing our records when the application has
# not configured logging; the `whatsup` command line configures it (cli.py).
logging.getLogger(__name__).addHandler(logging.NullHandler())

__all__ = ["__version__"]
