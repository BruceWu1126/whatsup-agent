# SPDX-FileCopyrightText: 2026 Bingda WU
# SPDX-License-Identifier: MIT

"""Ask a local LLM why your machine is slow, and get an answer grounded in real measurements.

`whatsup` gives an [Ollama](https://ollama.com) model one tool, `system_probe`,
that measures memory, CPU load, disk usage and the biggest processes. The
model calls it, reads the numbers, and answers by quoting them.

Modules:

- `whatsup.probe`: the measurements, and the tool's JSON schema;
- `whatsup.agent`: the tool-calling loop (`whatsup.agent.ask`);
- `whatsup.cli`: the `whatsup` command and its logging configuration.

Start with the [README](https://github.com/BruceWu1126/whatsup-agent#readme)
and the [tutorial](https://github.com/BruceWu1126/whatsup-agent/blob/main/docs/tutorials/tutorial.md).
"""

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

__all__ = ["__version__", "agent", "cli", "probe"]  # public API: also what pdoc documents
