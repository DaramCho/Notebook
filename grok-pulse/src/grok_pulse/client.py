"""HTTP client for the xAI Responses API.

Live Search via ``search_parameters`` on ``POST /v1/chat/completions`` has been
removed: those requests fail. Real-time X and web context is requested here,
on ``POST /v1/responses``, with the ``web_search`` and ``x_search`` tools.

https://docs.x.ai/developers/tools/web-search
https://docs.x.ai/developers/tools/x-search
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import date
from typing import Any

import httpx

from grok_pulse import __version__
from grok_pulse.config import TopicSpec
from grok_pulse.errors import APIError, APITimeoutError, MissingAPIKeyError, ParseError
from grok_pulse.models import DEFAULT_BASE_URL
from grok_pulse.prompt import build_payload

USER_AGENT = f"grok-pulse/{__version__}"
RETRY_STATUSES = {408, 429, 500, 502, 503, 504}
_MAX_RETRY_AFTER = 30.0
_MAX_BACKOFF = 8.0


class XAIClient:
    """Call ``POST /v1/responses`` with retries for timeouts and transient HTTP statuses."""

    def __init__(
        self,
        api_key: str | None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 90.0,
        max_attempts: int = 3,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        self.api_key = api_key.strip() if api_key else ""
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_attempts = max_attempts
        self.transport = transport
        self._sleep = sleep or time.sleep

    def research(
        self,
        topic: TopicSpec,
        *,
        model: str,
        as_of: date,
        lookback_days: int,
    ) -> dict[str, Any]:
        if not self.api_key:
            raise MissingAPIKeyError(
                "XAI_API_KEY is not set. Export it, or run with --dry-run or --mock."
            )
        if self.max_attempts < 1:
            raise APIError("max_attempts must be at least 1.")
        payload = build_payload(
            topic,
            model=model,
            as_of=as_of,
            lookback_days=lookback_days,
        )
        return self._post(payload)

    def _post(self, payload: dict[str, object]) -> dict[str, Any]:
        timeout = httpx.Timeout(self.timeout, connect=min(10.0, self.timeout))
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        with httpx.Client(
            base_url=self.base_url,
            timeout=timeout,
            transport=self.transport,
            headers={"User-Agent": USER_AGENT},
        ) as client:
            for attempt in range(self.max_attempts):
                try:
                    response = client.post("responses", json=payload, headers=headers)
                except httpx.TimeoutException as exc:
                    if attempt == self.max_attempts - 1:
                        raise APITimeoutError(
                            f"xAI API request timed out after {self.max_attempts} attempt(s)."
                        ) from exc
                    self._sleep(_backoff(attempt, None))
                    continue
                except httpx.TransportError as exc:
                    if attempt == self.max_attempts - 1:
                        raise APIError(
                            f"Could not reach the xAI API at {self.base_url}/responses: {exc}"
                        ) from exc
                    self._sleep(_backoff(attempt, None))
                    continue

                if response.status_code in RETRY_STATUSES:
                    if attempt == self.max_attempts - 1:
                        raise _status_error(response)
                    self._sleep(_backoff(attempt, response))
                    continue
                if response.status_code >= 400:
                    raise _status_error(response)
                return _json_object(response)
        raise APIError("xAI API request ended without a response.")


def _backoff(attempt: int, response: httpx.Response | None) -> float:
    if response is not None:
        header = response.headers.get("Retry-After")
        if header:
            try:
                parsed = float(header)
            except ValueError:
                parsed = -1.0
            if parsed >= 0:
                return min(parsed, _MAX_RETRY_AFTER)
    return min(0.5 * (2**attempt), _MAX_BACKOFF)


def _status_error(response: httpx.Response) -> APIError:
    detail = _error_detail(response)
    return APIError(
        f"xAI API error ({response.status_code}): {detail}",
        status_code=response.status_code,
    )


def _error_detail(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        body = None
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict) and error.get("message"):
            return str(error["message"])
        if isinstance(error, str) and error:
            return error
        if body.get("message"):
            return str(body["message"])
    text = response.text.strip()
    if text:
        return text[:500]
    return "the request failed"


def _json_object(response: httpx.Response) -> dict[str, Any]:
    try:
        body = response.json()
    except ValueError as exc:
        raise ParseError("xAI API returned a response that was not JSON.") from exc
    if not isinstance(body, dict):
        raise ParseError("xAI API returned JSON that was not an object.")
    return body
