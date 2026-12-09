from __future__ import annotations

from datetime import date

import httpx
import pytest
import respx

from grok_pulse.client import XAIClient
from grok_pulse.config import TopicSpec
from grok_pulse.errors import APIError, APITimeoutError, MissingAPIKeyError, ParseError

URL = "https://api.x.ai/v1/responses"
TOPIC = TopicSpec(name="AI agents", x_handles=("OpenAI",), keywords=("MCP",))
AS_OF = date(2026, 12, 8)
KEY = "super-secret-key"


def _client(**kwargs: object) -> XAIClient:
    defaults: dict[str, object] = {
        "api_key": KEY,
        "timeout": 5,
        "max_attempts": 3,
        "sleep": lambda _seconds: None,
    }
    defaults.update(kwargs)
    return XAIClient(**defaults)  # type: ignore[arg-type]


def _ok() -> httpx.Response:
    return httpx.Response(200, json={"output_text": '{"headline":"H","summary":"S"}'})


@respx.mock
def test_posts_responses_request_with_bearer_token() -> None:
    route = respx.post(URL).mock(return_value=_ok())
    body = _client().research(TOPIC, model="grok-4.7", as_of=AS_OF, lookback_days=1)
    assert body["output_text"].startswith("{")
    request = route.calls[0].request
    assert str(request.url) == URL
    assert request.headers["Authorization"] == f"Bearer {KEY}"
    payload = json_body(request)
    assert payload["model"] == "grok-4.7"
    assert payload["tools"][0]["type"] == "web_search"
    assert payload["tools"][1]["allowed_x_handles"] == ["OpenAI"]
    assert "search_parameters" not in payload
    assert KEY not in request.content.decode()


@respx.mock
def test_retries_transient_status_then_succeeds() -> None:
    delays: list[float] = []
    route = respx.post(URL).mock(
        side_effect=[
            httpx.Response(503, json={"error": {"message": "unavailable"}}),
            httpx.Response(429, headers={"Retry-After": "2.5"}, json={"error": "slow down"}),
            _ok(),
        ]
    )
    body = _client(sleep=delays.append).research(
        TOPIC, model="grok-4.7", as_of=AS_OF, lookback_days=1
    )
    assert "headline" in body["output_text"]
    assert route.call_count == 3
    assert delays == [0.5, 2.5]


@respx.mock
def test_does_not_retry_client_errors() -> None:
    route = respx.post(URL).mock(
        return_value=httpx.Response(401, json={"error": {"message": "Incorrect API key"}})
    )
    with pytest.raises(APIError, match="401") as caught:
        _client().research(TOPIC, model="grok-4.7", as_of=AS_OF, lookback_days=1)
    assert caught.value.status_code == 401
    assert "Incorrect API key" in str(caught.value)
    assert KEY not in str(caught.value)
    assert route.call_count == 1


@respx.mock
def test_timeout_retries_then_raises() -> None:
    delays: list[float] = []
    respx.post(URL).mock(side_effect=httpx.ReadTimeout("timed out"))
    with pytest.raises(APITimeoutError, match="timed out after 3"):
        _client(sleep=delays.append).research(TOPIC, model="grok-4.7", as_of=AS_OF, lookback_days=1)
    assert delays == [0.5, 1.0]


@respx.mock
def test_invalid_retry_after_uses_backoff() -> None:
    delays: list[float] = []
    respx.post(URL).mock(
        side_effect=[
            httpx.Response(500, headers={"Retry-After": "soon"}, text="nope"),
            _ok(),
        ]
    )
    _client(sleep=delays.append).research(TOPIC, model="grok-4.7", as_of=AS_OF, lookback_days=1)
    assert delays == [0.5]


@respx.mock
def test_connection_errors_are_retried() -> None:
    respx.post(URL).mock(side_effect=[httpx.ConnectError("refused"), _ok()])
    body = _client().research(TOPIC, model="grok-4.7", as_of=AS_OF, lookback_days=1)
    assert "summary" in body["output_text"]


@respx.mock
def test_non_json_success_is_a_parse_error() -> None:
    respx.post(URL).mock(return_value=httpx.Response(200, text="<html>no</html>"))
    with pytest.raises(ParseError, match="not JSON"):
        _client().research(TOPIC, model="grok-4.7", as_of=AS_OF, lookback_days=1)


def test_missing_key_does_not_build_a_request() -> None:
    with pytest.raises(MissingAPIKeyError, match="XAI_API_KEY"):
        _client(api_key="  ").research(TOPIC, model="grok-4.7", as_of=AS_OF, lookback_days=1)


def json_body(request: httpx.Request) -> dict[str, object]:
    return json_loads(request.content.decode())


def json_loads(text: str) -> dict[str, object]:
    import json

    value = json.loads(text)
    assert isinstance(value, dict)
    return value
