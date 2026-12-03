# SPDX-FileCopyrightText: 2026 Bingda WU
# SPDX-License-Identifier: MIT

"""Command-line entry point: `whatsup [QUESTION] [options]`.

This is the only module that configures logging: the library modules only
create loggers, and the application decides where the records go. Run
`whatsup --help` for the options.

Exit codes: 0 success, 1 error (refused request, failed measurement,
unexpected exception), 2 Ollama unreachable or invalid options.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import platform

from ollama import ResponseError

from whatsup import __version__
from whatsup.agent import DEFAULT_QUESTION, ask
from whatsup.probe import ASPECTS, ProbeError, system_probe

log = logging.getLogger(__name__)

DEFAULT_MODEL = os.environ.get("WHATSUP_MODEL", "qwen3.5:4b")
"""Model used without `--model`: `$WHATSUP_MODEL`, else `qwen3.5:4b`."""

CONSOLE_FORMAT = "%(levelname)-8s %(name)s: %(message)s"
"""Format of the log lines on stderr."""
FILE_FORMAT = "%(asctime)s %(levelname)-8s %(name)s (%(filename)s:%(lineno)d) %(message)s"
"""Format of the log lines in `--log-file`: with time, file and line number."""


def configure_logging(console_level: int = logging.INFO, log_file: str | None = None) -> None:
    """Send the records of the `whatsup` loggers to stderr, and optionally to a file.

    Only the `whatsup` logger is configured. Libraries (httpx, ollama) keep the
    root logger's default WARNING threshold, so `-v` shows our debug details
    without the HTTP traces of every request. Calling it again replaces the
    previous configuration.

    Args:
        console_level: lowest level printed on stderr (`logging.INFO`...).
        log_file: if given, every record from DEBUG up is appended to this
            file, with timestamps and line numbers.
    """
    logger = logging.getLogger("whatsup")
    for handler in logger.handlers[:]:  # calling twice must not duplicate the lines
        logger.removeHandler(handler)
        handler.close()
    logger.setLevel(logging.DEBUG)  # the handlers filter

    console = logging.StreamHandler()  # stderr: stdout stays for the answer
    console.setLevel(console_level)
    console.setFormatter(logging.Formatter(CONSOLE_FORMAT))
    logger.addHandler(console)

    if log_file:
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(logging.Formatter(FILE_FORMAT))
        logger.addHandler(file_handler)


def build_parser() -> argparse.ArgumentParser:
    """Describe the command-line options.

    Returns:
        The parser used by `main`.
    """
    parser = argparse.ArgumentParser(
        prog="whatsup",
        description="Ask a local Ollama model why this machine is slow. "
        "The model measures the machine through the system_probe tool before answering.",
    )
    parser.add_argument(
        "question", nargs="?", default=DEFAULT_QUESTION, help=f"question to ask (default: {DEFAULT_QUESTION!r})"
    )
    parser.add_argument(
        "-m",
        "--model",
        default=DEFAULT_MODEL,
        help="Ollama model with tool support (default: %(default)s, or $WHATSUP_MODEL)",
    )
    parser.add_argument("--max-steps", type=int, default=6, help="maximum number of model calls (default: %(default)s)")
    parser.add_argument(
        "--think", choices=["on", "off"], help="force the model's thinking mode on or off (default: model's choice)"
    )
    parser.add_argument(
        "--probe",
        choices=ASPECTS,
        metavar="ASPECT",
        help=f"print one measurement as JSON and exit, no LLM ({', '.join(ASPECTS)})",
    )
    verbosity = parser.add_mutually_exclusive_group()
    verbosity.add_argument(
        "-q", "--quiet", action="store_true", help="log only warnings and errors (hides the tool calls)"
    )
    verbosity.add_argument(
        "-v", "--verbose", action="store_true", help="also log debug details (messages sent, timings)"
    )
    parser.add_argument("--log-file", metavar="PATH", help="append a full DEBUG log with timestamps to PATH")
    parser.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the `whatsup` command.

    Args:
        argv: the arguments, without the program name; `None` reads
            `sys.argv`.

    Returns:
        The exit code (see the module documentation).
    """
    args = build_parser().parse_args(argv)
    level = logging.WARNING if args.quiet else logging.DEBUG if args.verbose else logging.INFO
    configure_logging(level, args.log_file)
    log.debug("whatsup %s on Python %s, arguments %s", __version__, platform.python_version(), vars(args))

    if args.probe:
        try:
            print(json.dumps(system_probe(args.probe), indent=2))
        except ProbeError as exc:
            log.error("%s", exc)
            return 1
        return 0

    think = None if args.think is None else args.think == "on"
    try:
        answer = ask(args.question, model=args.model, max_steps=args.max_steps, think=think)
    except ConnectionError as exc:  # nothing works without the server: stop here
        log.critical("cannot reach Ollama (%s). Start it with `ollama serve`.", exc)
        return 2
    except ResponseError as exc:  # the server answered, but refused: e.g. model not pulled
        log.error("Ollama refused the request for model %r: %s", args.model, exc.error)
        return 1
    except Exception:  # a bug: keep the traceback for the report
        log.exception("unexpected error; please report it with the output of `whatsup -v`")
        return 1
    print(answer)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
