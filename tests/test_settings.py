import os
import sys
from pathlib import Path

os.environ["WUSHILAND_MOCK"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import llm  # noqa: E402
import paths  # noqa: E402
from main import app  # noqa: E402

client = TestClient(app)
KEY = "sk-test-1234567890abcdefghij"


@pytest.fixture(autouse=True)
def _clean_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "ENV_PATH", tmp_path / ".env")
    monkeypatch.setenv("LLM_BACKEND", "openrouter")
    for name in ("OPENROUTER_API_KEY", "OPENAI_API_KEY", "LLM_DEFAULT", "LLM_CHEAP", "LLM_STRONG", "WUSHILAND_IMAGE_MODEL", "WUSHILAND_IMAGE_QUALITY"):
        monkeypatch.setenv(name, "x")  # recorded, so anything saved is undone after the test
        monkeypatch.delenv(name)
    yield
    llm.reset_client()


def save(**body):
    return client.put("/api/settings", json={"chat_model": "gpt-test", "image_quality": "low", **body})


def test_the_app_starts_unconfigured_and_says_so(monkeypatch):
    monkeypatch.setenv("WUSHILAND_MOCK", "0")
    assert client.get("/api/health").json()["configured"] is False
    r = client.post("/api/chat", json={"messages": [{"role": "user", "content": "hi"}]})
    assert r.status_code == 503 and "AI settings" in r.json()["detail"]


def test_saving_writes_the_file_and_applies_without_restart(monkeypatch):
    monkeypatch.setenv("WUSHILAND_MOCK", "0")
    body = save(api_key=KEY, image_model="gpt-image-test").json()
    assert body["chat_model"] == "gpt-test" and body["image_model"] == "gpt-image-test"
    assert client.get("/api/health").json()["configured"] is True
    text = paths.ENV_PATH.read_text()
    assert f"OPENROUTER_API_KEY={KEY}" in text and "LLM_DEFAULT=gpt-test" in text


def test_the_key_never_comes_back_to_the_browser():
    responses = [save(api_key=KEY), client.get("/api/settings"), client.get("/api/health")]
    for r in responses:
        assert KEY not in r.text
    assert client.get("/api/settings").json()["key_hint"] == "…ghij"


def test_saving_without_a_key_keeps_the_saved_one():
    save(api_key=KEY)
    assert save(chat_model="gpt-other").status_code == 200
    assert f"OPENROUTER_API_KEY={KEY}" in paths.ENV_PATH.read_text()


def test_first_save_needs_a_key():
    assert save().status_code == 400


def test_bad_values_cannot_inject_lines_into_the_file():
    assert save(api_key="sk-abc\nWUSHILAND_MOCK=1xxxxxxxxxxxxxxx").status_code == 422
    assert save(api_key=KEY, chat_model="gpt\nX=1").status_code == 422


def test_model_lists_are_sorted_into_chat_and_image(monkeypatch):
    ids = ["gpt-new", "gpt-image-1", "gpt-audio-1", "text-embedding-3", "whisper-1", "gpt-realtime", "o4-mini", "tts-1"]
    monkeypatch.setattr(llm, "list_models", lambda key: ids)
    body = client.post("/api/settings/models", json={"api_key": KEY}).json()
    assert body == {"chat": ["gpt-new", "o4-mini"], "image": ["gpt-image-1"]}


def test_rejected_key_explains(monkeypatch):
    def refuse(key):
        raise llm.LLMError("OpenRouter didn't accept that key.")
    monkeypatch.setattr(llm, "list_models", refuse)
    r = client.post("/api/settings/models", json={"api_key": KEY})
    assert r.status_code == 400 and "accept" in r.json()["detail"]


def test_checking_needs_a_key():
    assert client.post("/api/settings/models", json={}).status_code == 400
