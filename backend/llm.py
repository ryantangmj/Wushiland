"""Thin LLM wrapper. This is the only module that imports openai, so the
provider can be swapped by rewriting this file alone.

Returns plain dicts, never SDK objects.
"""

from __future__ import annotations

import os

from openai import OpenAI, OpenAIError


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
        raise MissingAPIKey(
            "OPENAI_API_KEY is not set. Export it in the backend's shell, "
            "or start the backend with WUSHILAND_MOCK=1 for canned demo output."
        )
    if _client is None:
        _client = OpenAI()  # reads OPENAI_API_KEY from the environment
    return _client


def chat(messages: list[dict], tools: list[dict] | None = None) -> dict:
    """One chat completion. Returns {"content": str | None, "tool_calls": [{id, name, arguments}]}
    where arguments is the raw JSON string from the model."""
    model = model_name()
    if not model:
        raise LLMError("WUSHILAND_MODEL is not set. Set it to the OpenAI model name to use.")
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
