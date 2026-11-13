"""whatsup: ask a local LLM why your machine is slow, with real measurements."""

from importlib.metadata import PackageNotFoundError, version

try:
    # The version lives only in pyproject.toml; read it from the installed metadata.
    __version__ = version("whatsup-agent")
except PackageNotFoundError:  # running from a source tree that is not installed
    __version__ = "0.0.0+unknown"

__all__ = ["__version__"]
