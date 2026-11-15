"""The single OpenAI-compatible client and chat-completion entry point."""

from __future__ import annotations

import logging
import time
from typing import Any

from openai import APIStatusError, AuthenticationError, OpenAI, OpenAIError

import llm_config

logger = logging.getLogger(__name__)
_clients: dict[float, OpenAI] = {}
MAX_RETRIES = 2


class LLMError(RuntimeError):
    """Any failure talking to the LLM provider. Messages are safe to show users."""


class MissingAPIKey(LLMError):
    pass


def model_name() -> str | None:
    """Compatibility name for the model shown in the existing UI and health check."""
    return llm_config.model("default")


def build_client(*, api_key: str | None = None, timeout: float | None = None) -> OpenAI:
    """Build every provider client used by this application."""
    try:
        backend = llm_config.backend()
    except ValueError as e:
        raise LLMError(str(e)) from None
    key = api_key or llm_config.api_key()
    if not key:
        provider = "OpenRouter" if backend == "openrouter" else "OpenAI"
        raise MissingAPIKey(f"Add your {provider} key in Brand tools > AI settings.")
    options: dict[str, Any] = {"api_key": key, "timeout": timeout if timeout is not None else llm_config.timeout_seconds(), "max_retries": 0}
    if backend == "openrouter":
        options["base_url"] = llm_config.OPENROUTER_BASE_URL
    return OpenAI(**options)


def get_client(*, timeout: float | None = None) -> OpenAI:
    """Return a cached client. This is the only client used outside this module."""
    actual_timeout = timeout if timeout is not None else llm_config.timeout_seconds()
    if actual_timeout not in _clients:
        _clients[actual_timeout] = build_client(timeout=actual_timeout)
    return _clients[actual_timeout]


def reset_client() -> None:
    """Forget the client, so a newly saved key is used from the next request."""
    _clients.clear()


_NOT_CHAT = ("audio", "realtime", "tts", "transcribe", "image", "search", "embedding", "instruct", "moderation")


def is_chat_model(model: str) -> bool:
    if "/" in model:
        return not any(word in model.lower() for word in _NOT_CHAT)
    return model.startswith(("gpt-", "o1", "o3", "o4", "chatgpt-")) and not any(w in model for w in _NOT_CHAT)


def list_models(api_key: str) -> list[str]:
    """Model ids this key can use, newest first."""
    try:
        found = build_client(api_key=api_key, timeout=20).models.list().data
    except AuthenticationError:
        raise LLMError(f"{llm_config.backend().title()} didn't accept that key. Check you copied all of it.") from None
    except OpenAIError as e:
        raise LLMError(f"Couldn't reach {llm_config.backend().title()} ({type(e).__name__}). Check your internet connection.") from None
    return [m.id for m in sorted(found, key=lambda m: getattr(m, "created", 0), reverse=True)]


def _extra_body(role: str) -> dict | None:
    if llm_config.backend() != "openrouter":
        return None
    return {"models": llm_config.fallback_models(role), "provider": llm_config.provider_controls()}


def _log(role: str, requested: str | None, response: Any | None, started: float, error: Exception | None = None) -> None:
    usage = getattr(response, "usage", None)
    logger.info(
        "llm_call role=%s requested_model=%s answered_model=%s latency_ms=%d input_tokens=%s output_tokens=%s error_type=%s",
        role, requested, getattr(response, "model", None), round((time.monotonic() - started) * 1000),
        getattr(usage, "prompt_tokens", None), getattr(usage, "completion_tokens", None), type(error).__name__ if error else None,
    )


def complete(role: str, messages: list[dict], **kwargs: Any) -> dict:
    """Run one chat completion for a configured role, preserving API kwargs such as tools."""
    try:
        requested = llm_config.model(role)
    except ValueError as e:
        raise LLMError(str(e)) from None
    if not requested:
        raise MissingAPIKey(f"Set LLM_{role.upper()} to choose the {role} writing model in Brand tools > AI settings.")
    params: dict[str, Any] = {"model": requested, "messages": messages, **kwargs}
    extra_body = _extra_body(role)
    if extra_body is not None:
        params["extra_body"] = extra_body
    started = time.monotonic()
    for attempt in range(MAX_RETRIES + 1):
        try:
            response = get_client().chat.completions.create(**params)
            _log(role, requested, response, started)
            message = response.choices[0].message
            return {
                "content": message.content,
                "tool_calls": [
                    {"id": call.id, "name": call.function.name, "arguments": call.function.arguments or "{}"}
                    for call in (message.tool_calls or [])
                ],
            }
        except APIStatusError as e:
            retryable = e.status_code == 429 or e.status_code >= 500
            if retryable and attempt < MAX_RETRIES:
                time.sleep(0.25 * (2 ** attempt))
                continue
            _log(role, requested, None, started, e)
            raise LLMError(f"LLM request failed ({type(e).__name__}): {getattr(e, 'message', str(e))}") from None
        except OpenAIError as e:
            _log(role, requested, None, started, e)
            raise LLMError(f"LLM request failed ({type(e).__name__}): {getattr(e, 'message', str(e))}") from None
