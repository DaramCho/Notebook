"""Daily technology and market briefings from Grok's live X and web search."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("grok-pulse")
except PackageNotFoundError:  # running from a source tree that is not installed
    __version__ = "0.1.0"

__all__ = ["__version__"]
