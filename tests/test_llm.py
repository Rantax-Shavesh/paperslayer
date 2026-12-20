"""Tests for the LLM helpers and offline/live mode detection."""

import pytest

from src.llm import LLMClient, LLMConfig, extract_json


def test_extract_json_plain() -> None:
    assert extract_json('prefix {"a": 1} suffix') == {"a": 1}


def test_extract_json_fenced_and_nested() -> None:
    reply = '```json\n{"a": {"b": [1, 2]}}\n```'
    assert extract_json(reply) == {"a": {"b": [1, 2]}}


def test_extract_json_invalid_raises() -> None:
    with pytest.raises(ValueError):
        extract_json("no json here")


def test_offline_mode_label() -> None:
    client = LLMClient()
    assert "Offline" in client.mode_label


def test_live_mode_label() -> None:
    client = LLMClient(LLMConfig(api_key="k", base_url="http://localhost", model="demo-model"))
    assert client.mode_label == "Live model: demo-model"


def test_offline_chat_returns_mock_reply() -> None:
    client = LLMClient()
    reply = client.chat("[TASK:chat] You are a test.", "hello")
    assert isinstance(reply, str)
    assert reply
