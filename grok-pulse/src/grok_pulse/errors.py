"""Errors raised by grok-pulse."""


class GrokPulseError(Exception):
    """Base class for errors this package raises on purpose."""


class ConfigError(GrokPulseError):
    """The CLI flags or config file cannot be used as given."""


class MissingAPIKeyError(GrokPulseError):
    """A live request was attempted without ``XAI_API_KEY``."""


class APIError(GrokPulseError):
    """The xAI API returned an error, or the HTTP call failed."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class APITimeoutError(APIError):
    """The xAI API did not respond before the timeout and retries were used up."""


class ParseError(GrokPulseError):
    """A model response could not be turned into a briefing."""
