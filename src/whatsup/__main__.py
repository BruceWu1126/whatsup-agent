"""Allow `python -m whatsup`."""

from whatsup.cli import main

if __name__ == "__main__":  # not when the module is only imported (doctest collection)
    raise SystemExit(main())
