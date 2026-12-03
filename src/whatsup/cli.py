"""Command-line entry point: `whatsup [QUESTION] [options]`."""

from __future__ import annotations

import argparse
import json
import os
import sys

from whatsup import __version__
from whatsup.agent import DEFAULT_QUESTION, ask
from whatsup.probe import ASPECTS, system_probe

DEFAULT_MODEL = os.environ.get("WHATSUP_MODEL", "qwen3.5:4b")


def build_parser() -> argparse.ArgumentParser:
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
    parser.add_argument("-q", "--quiet", action="store_true", help="do not print the tool calls")
    parser.add_argument(
        "--probe",
        choices=ASPECTS,
        metavar="ASPECT",
        help=f"print one measurement as JSON and exit, no LLM ({', '.join(ASPECTS)})",
    )
    parser.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.probe:
        print(json.dumps(system_probe(args.probe), indent=2))
        return 0

    log = (lambda _line: None) if args.quiet else (lambda line: print(line, file=sys.stderr))
    think = None if args.think is None else args.think == "on"
    try:
        answer = ask(args.question, model=args.model, max_steps=args.max_steps, think=think, log=log)
    except ConnectionError as exc:
        print(f"error: cannot reach Ollama ({exc}). Start it with `ollama serve`.", file=sys.stderr)
        return 2
    except Exception as exc:  # e.g. ollama.ResponseError: model not found
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(answer)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
