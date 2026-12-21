"""Tests for the LLM helpers, mode detection and the HTTP retry logic."""

from typing import Any

import pytest
import requests

from src.llm import LLMClient, LLMConfig, LLMError, extract_json


def test_extract_json_plain() -> None:
    assert extract_json('prefix {"a": 1} suffix') == {"a": 1}


def test_extract_json_fenced_and_nested() -> None:
    reply = '```json\n{"a": {"b": [1, 2]}}\n```'
    assert extract_json(reply) == {"a": {"b": [1, 2]}}


def test_extract_json_multiple_fenced_blocks() -> None:
    reply = 'First:\n```json\n{"a": 1}\n```\nSecond:\n```json\n{"b": {"c": 2}}\n```'
    assert extract_json(reply) == {"a": 1}


def test_extract_json_invalid_raises() -> None:
    with pytest.raises(ValueError):
        extract_json("no json here")


def test_offline_mode_label() -> None:
    client = LLMClient()
    assert "Offline" in client.mode_label


def test_live_mode_label() -> None:
    client = LLMClient(LLMConfig(api_key="k", base_url="http://localhost", model="demo-model"))
    assert client.mode_label == "Live model: demo-model"


def test_draft_model_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PAPERSLAYER_MODEL_DRAFT", "big-model")
    assert LLMClient().config.draft_model == "big-model"


def test_image_chat_requires_a_live_model() -> None:
    with pytest.raises(LLMError, match="live model"):
        LLMClient().chat_with_image("sys", "read this", "aGVsbG8=", "image/png")


def test_fallback_endpoints_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PAPERSLAYER_FALLBACK_1_API_KEY", "k2")
    monkeypatch.setenv("PAPERSLAYER_FALLBACK_1_BASE_URL", "http://second")
    monkeypatch.setenv("PAPERSLAYER_FALLBACK_1_MODEL", "m2")
    client = LLMClient()
    assert len(client.fallback_configs) == 1
    assert client.fallback_configs[0].base_url == "http://second"


def test_rotates_to_fallback_when_primary_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    client = LLMClient(LLMConfig(api_key="k1", base_url="http://primary", model="m1"))
    client.fallback_configs = [LLMConfig(api_key="k2", base_url="http://second", model="m2")]

    def fake_post(url: str, *args: Any, **kwargs: Any) -> _FakeResponse:
        if url.startswith("http://primary"):
            return _FakeResponse(401)
        return _FakeResponse(200, _reply("from fallback"))

    monkeypatch.setattr("src.llm.requests.post", fake_post)
    assert client.chat("sys", "user") == "from fallback"


def test_mode_label_shows_fallbacks() -> None:
    client = LLMClient(LLMConfig(api_key="k", base_url="http://x", model="m"))
    client.fallback_configs = [LLMConfig(api_key="k2", base_url="http://y", model="m2")]
    assert "1 fallback" in client.mode_label


def test_offline_chat_returns_mock_reply() -> None:
    client = LLMClient()
    reply = client.chat("[TASK:chat] You are a test.", "hello")
    assert isinstance(reply, str)
    assert reply


# --- Live HTTP behavior, exercised with a fake transport (no network) ---------


class _FakeResponse:
    def __init__(self, status_code: int, payload: dict[str, Any] | None = None) -> None:
        self.status_code = status_code
        self._payload = payload or {}

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(response=self)

    def json(self) -> dict[str, Any]:
        return self._payload


def _reply(content: str) -> dict[str, Any]:
    return {"choices": [{"message": {"content": content}}]}


def _live_client() -> LLMClient:
    return LLMClient(LLMConfig(api_key="k", base_url="http://fake", model="m"))


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("src.llm.time.sleep", lambda *_: None)


def test_http_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("src.llm.requests.post", lambda *a, **k: _FakeResponse(200, _reply("hello")))
    assert _live_client().chat("sys", "user") == "hello"


def test_http_json_mode_is_dropped_after_400(monkeypatch: pytest.MonkeyPatch) -> None:
    payloads: list[dict[str, Any]] = []

    def fake_post(*args: Any, **kwargs: Any) -> _FakeResponse:
        payloads.append({**kwargs["json"]})  # copy: the client mutates its payload
        if len(payloads) == 1:
            return _FakeResponse(400)
        return _FakeResponse(200, _reply("ok"))

    monkeypatch.setattr("src.llm.requests.post", fake_post)
    assert _live_client().chat("sys", "user", json_mode=True) == "ok"
    assert "response_format" in payloads[0]
    assert "response_format" not in payloads[1]


def test_http_client_error_is_not_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def fake_post(*args: Any, **kwargs: Any) -> _FakeResponse:
        calls.append(1)
        return _FakeResponse(401)

    monkeypatch.setattr("src.llm.requests.post", fake_post)
    with pytest.raises(LLMError, match="HTTP 401"):
        _live_client().chat("sys", "user")
    assert len(calls) == 1


@pytest.mark.parametrize("status", [429, 500])
def test_http_server_error_is_retried_then_fails(
    monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    calls = []

    def fake_post(*args: Any, **kwargs: Any) -> _FakeResponse:
        calls.append(1)
        return _FakeResponse(status)

    monkeypatch.setattr("src.llm.requests.post", fake_post)
    with pytest.raises(LLMError):
        _live_client().chat("sys", "user")
    assert len(calls) == 3


def test_http_empty_content_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "src.llm.requests.post", lambda *a, **k: _FakeResponse(200, _reply("   "))
    )
    with pytest.raises(LLMError):
        _live_client().chat("sys", "user")
