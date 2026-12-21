"""LLM access layer.

PaperSlayer talks to any OpenAI-compatible chat completions endpoint. Several
endpoints can be configured (a primary plus numbered fallbacks); a request that
fails on one silently rotates to the next. When no endpoint is configured it
falls back to a deterministic offline "mock brain", so the app always works.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, replace
from typing import Any

import requests
from dotenv import load_dotenv

from . import mock_brain

_RETRIES = 3
_BACKOFF_SECONDS = 1.5
_MAX_FALLBACKS = 5


@dataclass(frozen=True)
class LLMConfig:
    """Connection settings for one chat endpoint."""

    api_key: str | None
    base_url: str
    model: str | None
    draft_model: str | None = None

    @property
    def live(self) -> bool:
        """Whether a real model is configured."""
        return bool(self.api_key and self.model)


def _setting(name: str) -> str | None:
    """Read a setting from the environment, falling back to Streamlit secrets."""
    value = os.getenv(name)
    if value:
        return value
    try:
        import streamlit as st
        from streamlit.errors import StreamlitSecretNotFoundError

        secret = st.secrets.get(name)
    except (ImportError, StreamlitSecretNotFoundError):
        return None
    return str(secret) if secret else None


def _fallback_config(index: int) -> LLMConfig:
    prefix = f"PAPERSLAYER_FALLBACK_{index}_"
    return LLMConfig(
        api_key=_setting(f"{prefix}API_KEY"),
        base_url=(_setting(f"{prefix}BASE_URL") or "https://api.openai.com/v1").rstrip("/"),
        model=_setting(f"{prefix}MODEL"),
    )


def load_configs() -> list[LLMConfig]:
    """All configured endpoints: the primary followed by the fallbacks."""
    load_dotenv()
    primary = LLMConfig(
        api_key=_setting("PAPERSLAYER_API_KEY") or _setting("OPENAI_API_KEY"),
        base_url=(_setting("PAPERSLAYER_BASE_URL") or "https://api.openai.com/v1").rstrip("/"),
        model=_setting("PAPERSLAYER_MODEL"),
        draft_model=_setting("PAPERSLAYER_MODEL_DRAFT"),
    )
    configs = [primary]
    for index in range(1, _MAX_FALLBACKS + 1):
        fallback = _fallback_config(index)
        if fallback.api_key and fallback.model:
            configs.append(fallback)
    return configs


def load_config() -> LLMConfig:
    """The primary endpoint."""
    return load_configs()[0]


class LLMError(RuntimeError):
    """Raised when an LLM endpoint fails after retries."""


def extract_json(text: str) -> dict[str, Any]:
    """Pull the first parseable JSON object out of a model reply.

    Args:
        text: Raw model output, possibly with markdown fences or prose.

    Returns:
        The parsed JSON object.

    Raises:
        ValueError: If no JSON object can be parsed.
    """
    candidates: list[str] = []
    for block in re.findall(r"```(?:json)?\s*(.*?)```", text, re.DOTALL):
        start, end = block.find("{"), block.rfind("}")
        if start != -1 and end > start:
            candidates.append(block[start : end + 1])
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        candidates.append(text[start : end + 1])
    for candidate in candidates:
        try:
            data = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data
    raise ValueError(f"No JSON object found in reply: {text[:200]!r}")


class LLMClient:
    """Chat client with retries, endpoint fallback and an offline brain."""

    def __init__(self, config: LLMConfig | None = None) -> None:
        if config is not None:
            self.config = config
            self.fallback_configs: list[LLMConfig] = []
        else:
            configs = load_configs()
            self.config = configs[0]
            self.fallback_configs = configs[1:]

    @property
    def all_configs(self) -> list[LLMConfig]:
        """The primary endpoint followed by the fallbacks."""
        return [self.config, *self.fallback_configs]

    @property
    def mode_label(self) -> str:
        """Human-readable description of the current mode."""
        if self.config.live:
            extra = f" (+{len(self.fallback_configs)} fallback)" if self.fallback_configs else ""
            return f"Live model: {self.config.model}{extra}"
        return "Offline demo mode (no API key configured)"

    def with_model(self, model: str) -> LLMClient:
        """A clone of this client that uses a different primary model."""
        clone = LLMClient(replace(self.config, model=model))
        clone.fallback_configs = list(self.fallback_configs)
        return clone

    def chat(self, system: str, user: str, *, json_mode: bool = False) -> str:
        """Send one chat turn, rotating through endpoints until one answers.

        Args:
            system: System prompt (carries the [TASK:...] marker).
            user: User prompt.
            json_mode: Ask the endpoint for a JSON object reply.

        Returns:
            The model reply.

        Raises:
            LLMError: If every endpoint fails.
        """
        if not any(endpoint.live for endpoint in self.all_configs):
            return mock_brain.respond(system, user, json_mode=json_mode)
        errors: list[str] = []
        for endpoint in self.all_configs:
            if not endpoint.live:
                continue
            try:
                return self._chat_with(endpoint, system, user, json_mode=json_mode)
            except LLMError as exc:
                errors.append(f"{endpoint.model or endpoint.base_url}: {exc}")
        raise LLMError("All LLM endpoints failed - " + " | ".join(errors))

    def _chat_with(
        self, endpoint: LLMConfig, system: str, user: str, *, json_mode: bool
    ) -> str:
        payload: dict[str, Any] = {
            "model": endpoint.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.2,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        return self._send(endpoint, payload)

    def chat_with_image(self, system: str, user: str, image_b64: str, mime: str) -> str:
        """Send text plus one image and return the reply (live models only).

        Args:
            system: System prompt.
            user: Text instruction (e.g. "transcribe this letter").
            image_b64: Base64-encoded image bytes.
            mime: Image MIME type, e.g. "image/png".

        Returns:
            The model reply.

        Raises:
            LLMError: Without a live model, or if every endpoint fails.
        """
        if not any(endpoint.live for endpoint in self.all_configs):
            raise LLMError("Reading images needs a live model - paste the text instead.")
        errors: list[str] = []
        for endpoint in self.all_configs:
            if not endpoint.live:
                continue
            payload: dict[str, Any] = {
                "model": endpoint.model,
                "messages": [
                    {"role": "system", "content": system},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": user},
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:{mime};base64,{image_b64}"},
                            },
                        ],
                    },
                ],
                "temperature": 0.1,
            }
            try:
                return self._send(endpoint, payload)
            except LLMError as exc:
                errors.append(f"{endpoint.model or endpoint.base_url}: {exc}")
        raise LLMError("All LLM endpoints failed - " + " | ".join(errors))

    def _send(self, endpoint: LLMConfig, payload: dict[str, Any]) -> str:
        """POST with retries; drop JSON mode once if the endpoint rejects it."""
        last_error: Exception | None = None
        for attempt in range(1, _RETRIES + 1):
            try:
                return self._post(endpoint, payload)
            except requests.HTTPError as exc:
                status = exc.response.status_code if exc.response is not None else None
                if status == 400 and "response_format" in payload:
                    # Some OpenAI-compatible endpoints reject JSON mode: retry without it.
                    payload.pop("response_format", None)
                    return self._send(endpoint, payload)
                if status is not None and status != 429 and status < 500:
                    raise LLMError(
                        f"LLM endpoint rejected the request (HTTP {status}); "
                        "check your API key, model name and base URL."
                    ) from exc
                last_error = exc
                if attempt < _RETRIES and status == 429:
                    # Rate limits need a longer cool-down than transient errors.
                    time.sleep(_BACKOFF_SECONDS * attempt * 4)
                    continue
            except (requests.RequestException, KeyError, IndexError, ValueError) as exc:
                last_error = exc
            if attempt < _RETRIES:
                time.sleep(_BACKOFF_SECONDS * attempt)
        raise LLMError(f"LLM request failed after {_RETRIES} attempts: {last_error}") from last_error

    def _post(self, endpoint: LLMConfig, payload: dict[str, Any]) -> str:
        """Send one request and return the reply text."""
        response = requests.post(
            f"{endpoint.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {endpoint.api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=(10, 90),
        )
        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError("LLM returned empty content")
        return content
