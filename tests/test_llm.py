import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import llm  # noqa: E402
import llm_config  # noqa: E402


class FakeCreate:
    def __init__(self, replies):
        self.replies = iter(replies)
        self.calls = []

    def __call__(self, **kwargs):
        self.calls.append(kwargs)
        reply = next(self.replies)
        if isinstance(reply, Exception):
            raise reply
        return reply


def response(model="openai/gpt-4.1-mini"):
    return SimpleNamespace(
        model=model,
        usage=SimpleNamespace(prompt_tokens=3, completion_tokens=2),
        choices=[SimpleNamespace(message=SimpleNamespace(content="ok", tool_calls=[]))],
    )


def fake_client(create):
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


@pytest.fixture(autouse=True)
def llm_environment(monkeypatch):
    for name in ("LLM_BACKEND", "OPENROUTER_API_KEY", "OPENAI_API_KEY", "LLM_DEFAULT", "LLM_CHEAP", "LLM_STRONG", "LLM_FALLBACKS",
                 "LLM_ALLOW_FALLBACKS", "LLM_REQUIRE_PARAMETERS", "LLM_DATA_COLLECTION", "LLM_ZDR", "LLM_TIMEOUT_SECONDS"):
        monkeypatch.delenv(name, raising=False)
    llm.reset_client()


def test_openrouter_builds_expected_client_and_request(monkeypatch):
    created = {}
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("LLM_DEFAULT", "openai/gpt-4.1-mini")
    monkeypatch.setenv("LLM_FALLBACKS", "openai/gpt-4.1-nano,openai/gpt-4.1")
    monkeypatch.setattr(llm, "OpenAI", lambda **kwargs: created.update(kwargs) or object())
    llm.build_client()
    assert created["base_url"] == "https://openrouter.ai/api/v1"
    create = FakeCreate([response()])
    monkeypatch.setattr(llm, "get_client", lambda: fake_client(create))
    llm.complete("default", [{"role": "user", "content": "hello"}])
    assert create.calls[0]["extra_body"] == {
        "models": ["openai/gpt-4.1-mini", "openai/gpt-4.1-nano", "openai/gpt-4.1"],
        "provider": {"allow_fallbacks": True, "require_parameters": True, "data_collection": "deny", "zdr": False},
    }


def test_openai_uses_plain_role_model_without_extra_body(monkeypatch):
    monkeypatch.setenv("LLM_BACKEND", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("LLM_DEFAULT", "openai/gpt-4.1-mini")
    create = FakeCreate([response("gpt-4.1-mini")])
    monkeypatch.setattr(llm, "get_client", lambda: fake_client(create))
    llm.complete("default", [{"role": "user", "content": "hello"}])
    assert create.calls[0]["model"] == "gpt-4.1-mini"
    assert "extra_body" not in create.calls[0]


def test_role_model_mapping_and_empty_fallbacks(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("LLM_CHEAP", "openai/gpt-4.1-nano")
    create = FakeCreate([response("openai/gpt-4.1-nano")])
    monkeypatch.setattr(llm, "get_client", lambda: fake_client(create))
    llm.complete("cheap", [{"role": "user", "content": "hello"}])
    assert create.calls[0]["model"] == "openai/gpt-4.1-nano"
    assert create.calls[0]["extra_body"]["models"] == ["openai/gpt-4.1-nano"]


def test_429_retries(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("LLM_DEFAULT", "openai/gpt-4.1-mini")
    rate_limited = llm.APIStatusError("rate limited", response=httpx.Response(429, request=httpx.Request("POST", "https://example.test")), body=None)
    create = FakeCreate([rate_limited, response()])
    monkeypatch.setattr(llm, "get_client", lambda: fake_client(create))
    monkeypatch.setattr(llm.time, "sleep", lambda _: None)
    assert llm.complete("default", [{"role": "user", "content": "hello"}])["content"] == "ok"
    assert len(create.calls) == 2
