"""Thin LLM wrapper. This is the only module that imports openai, so the
provider can be swapped by rewriting this file alone.

Returns plain dicts, never SDK objects.
"""

from __future__ import annotations

import os

from openai import AuthenticationError, OpenAI, OpenAIError


class LLMError(RuntimeError):
    """Any failure talking to the LLM provider. Messages are safe to show users."""


class MissingAPIKey(LLMError):
    pass


_client: OpenAI | None = None


def model_name() -> str | None:
    return os.getenv("WUSHILAND_MODEL") or None


def _get_client() -> OpenAI:
    global _client
    if not os.getenv("OPENAI_API_KEY"):
        raise MissingAPIKey("Add your OpenAI key in Brand tools > AI settings.")
    if _client is None:
        _client = OpenAI()  # reads OPENAI_API_KEY from the environment
    return _client


def reset_client() -> None:
    """Forget the client, so a newly saved key is used from the next request."""
    global _client
    _client = None


_NOT_CHAT = ("audio", "realtime", "tts", "transcribe", "image", "search", "embedding", "instruct", "moderation")


def is_chat_model(model: str) -> bool:
    return model.startswith(("gpt-", "o1", "o3", "o4", "chatgpt-")) and not any(w in model for w in _NOT_CHAT)


def list_models(api_key: str) -> list[str]:
    """Model ids this key can use, newest first."""
    try:
        found = OpenAI(api_key=api_key, timeout=20, max_retries=0).models.list().data
    except AuthenticationError:
        raise LLMError("OpenAI didn't accept that key. Check you copied all of it.") from None
    except OpenAIError as e:
        raise LLMError(f"Couldn't reach OpenAI ({type(e).__name__}). Check your internet connection.") from None
    return [m.id for m in sorted(found, key=lambda m: m.created, reverse=True)]


def chat(messages: list[dict], tools: list[dict] | None = None) -> dict:
    """One chat completion. Returns {"content": str | None, "tool_calls": [{id, name, arguments}]}
    where arguments is the raw JSON string from the model."""
    model = model_name()
    if not model:
        raise MissingAPIKey("Choose a writing model in Brand tools > AI settings.")
    kwargs: dict = {"model": model, "messages": messages}
    if tools:
        kwargs["tools"] = tools
    try:
        resp = _get_client().chat.completions.create(**kwargs)
    except OpenAIError as e:
        raise LLMError(f"LLM request failed ({type(e).__name__}): {getattr(e, 'message', str(e))}") from None
    msg = resp.choices[0].message
    return {
        "content": msg.content,
        "tool_calls": [
            {"id": c.id, "name": c.function.name, "arguments": c.function.arguments or "{}"}
            for c in (msg.tool_calls or [])
        ],
    }


def complete(system: str, user: str) -> str:
    """Single-turn text completion with no tools."""
    reply = chat([{"role": "system", "content": system}, {"role": "user", "content": user}])
    return (reply["content"] or "").strip()
