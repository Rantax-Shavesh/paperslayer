"""LLM access layer.

PaperSlayer talks to any OpenAI-compatible chat completions endpoint. When no
API key and model are configured it falls back to a deterministic offline
"mock brain", so the app (and the demo) always works.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from typing import Any

import requests
from dotenv import load_dotenv

from . import mock_brain

_RETRIES = 3
_BACKOFF_SECONDS = 1.5


@dataclass(frozen=True)
class LLMConfig:
    """Connection settings for the chat model."""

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


def load_config() -> LLMConfig:
    """Read LLM settings from the environment (and a local .env if present)."""
    load_dotenv()
    return LLMConfig(
        api_key=_setting("PAPERSLAYER_API_KEY") or _setting("OPENAI_API_KEY"),
        base_url=(_setting("PAPERSLAYER_BASE_URL") or "https://api.openai.com/v1").rstrip("/"),
        model=_setting("PAPERSLAYER_MODEL"),
        draft_model=_setting("PAPERSLAYER_MODEL_DRAFT"),
    )


class LLMError(RuntimeError):
    """Raised when the LLM endpoint fails after retries."""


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
    """Chat client with retries and an offline fallback brain."""

    def __init__(self, config: LLMConfig | None = None) -> None:
        self.config = config or load_config()

    @property
    def mode_label(self) -> str:
        """Human-readable description of the current mode."""
        if self.config.live:
            return f"Live model: {self.config.model}"
        return "Offline demo mode (no API key configured)"

    def chat(self, system: str, user: str, *, json_mode: bool = False) -> str:
        """Send one chat turn and return the reply text.

        Args:
            system: System prompt (carries the [TASK:...] marker).
            user: User prompt.
            json_mode: Ask the endpoint for a JSON object reply.

        Returns:
            The model reply.

        Raises:
            LLMError: If the endpoint fails after retries.
        """
        if not self.config.live:
            return mock_brain.respond(system, user, json_mode=json_mode)

        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.2,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        last_error: Exception | None = None
        for attempt in range(1, _RETRIES + 1):
            try:
                try:
                    return self._post(payload)
                except requests.HTTPError as exc:
                    status = exc.response.status_code if exc.response is not None else None
                    if status == 400 and "response_format" in payload:
                        # Some OpenAI-compatible endpoints reject JSON mode: retry without it.
                        payload.pop("response_format", None)
                        return self._post(payload)
                    raise
            except requests.HTTPError as exc:
                status = exc.response.status_code if exc.response is not None else None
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
            LLMError: Without a live model, or if the endpoint fails after retries.
        """
        if not self.config.live:
            raise LLMError("Reading images needs a live model - paste the text instead.")
        payload: dict[str, Any] = {
            "model": self.config.model,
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
        last_error: Exception | None = None
        for attempt in range(1, _RETRIES + 1):
            try:
                return self._post(payload)
            except requests.HTTPError as exc:
                status = exc.response.status_code if exc.response is not None else None
                if status is not None and status != 429 and status < 500:
                    raise LLMError(
                        f"LLM endpoint rejected the image request (HTTP {status})."
                    ) from exc
                last_error = exc
                if attempt < _RETRIES and status == 429:
                    time.sleep(_BACKOFF_SECONDS * attempt * 4)
                    continue
            except (requests.RequestException, KeyError, IndexError, ValueError) as exc:
                last_error = exc
            if attempt < _RETRIES:
                time.sleep(_BACKOFF_SECONDS * attempt)
        raise LLMError(f"Image request failed after {_RETRIES} attempts: {last_error}") from last_error

    def _post(self, payload: dict[str, Any]) -> str:
        """Send one request and return the reply text."""
        response = requests.post(
            f"{self.config.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.config.api_key}",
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
