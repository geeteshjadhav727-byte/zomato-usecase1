"""OpenAI-compatible LLM client."""

from __future__ import annotations

import logging
from typing import Any, Protocol

from src.common.config import Settings, get_settings

logger = logging.getLogger(__name__)


class LLMError(RuntimeError):
    """Raised when the LLM call fails or returns unusable content."""


class LLMConfigError(LLMError):
    """Raised when LLM credentials/config are missing or invalid."""


class LLMClient(Protocol):
    def complete(self, messages: list[dict[str, str]]) -> str: ...


class OpenAICompatibleClient:
    """Chat completions via the official OpenAI SDK (works with compatible gateways)."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        if not self.settings.has_llm_credentials:
            raise LLMConfigError(
                "LLM_API_KEY is not set. Paste your Groq key into the project .env "
                "file (LLM_API_KEY=...), or run with --no-llm / use_llm=False for "
                "heuristic ranking only."
            )

        try:
            from openai import OpenAI
        except ImportError as exc:
            raise LLMError(
                "openai package is not installed. Run: pip install openai"
            ) from exc

        kwargs: dict[str, Any] = {"api_key": self.settings.llm_api_key}
        base = self.settings.llm_base_url.strip()
        if base:
            kwargs["base_url"] = base
        self._client = OpenAI(**kwargs)
        self._model = self.settings.llm_model

    def complete(self, messages: list[dict[str, str]]) -> str:
        kwargs: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": 0.2,
        }
        # Prefer JSON mode when supported; retry without for compatible gateways
        try:
            response = self._client.chat.completions.create(
                **kwargs,
                response_format={"type": "json_object"},
            )
        except Exception as first_exc:  # noqa: BLE001
            logger.info(
                "LLM JSON mode failed (%s); retrying without response_format",
                first_exc,
            )
            try:
                response = self._client.chat.completions.create(**kwargs)
            except Exception as exc:  # noqa: BLE001
                logger.warning("LLM request failed: %s", exc)
                raise LLMError(str(exc)) from exc

        try:
            content = response.choices[0].message.content
        except (AttributeError, IndexError, TypeError) as exc:
            raise LLMError("LLM response missing message content") from exc

        if not content or not str(content).strip():
            raise LLMError("LLM returned an empty response")
        return str(content)


class FakeLLMClient:
    """Deterministic client for tests."""

    def __init__(self, response: str | Exception) -> None:
        self._response = response

    def complete(self, messages: list[dict[str, str]]) -> str:
        if isinstance(self._response, Exception):
            raise self._response
        return self._response


def create_llm_client(settings: Settings | None = None) -> OpenAICompatibleClient:
    return OpenAICompatibleClient(settings=settings)
