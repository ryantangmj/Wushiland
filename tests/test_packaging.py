import importlib
import os
import sys
from pathlib import Path

os.environ["WUSHILAND_MOCK"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import launcher  # noqa: E402
import paths  # noqa: E402
from main import app  # noqa: E402

client = TestClient(app)


@pytest.fixture
def settings_file(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "ENV_PATH", tmp_path / ".env")
    monkeypatch.setenv("WUSHILAND_MOCK", "0")
    monkeypatch.setenv("OPENROUTER_API_KEY", "x")
    monkeypatch.delenv("OPENROUTER_API_KEY")
    return tmp_path / ".env"


def test_demo_mode_works_with_no_key_and_is_remembered(settings_file):
    assert client.get("/api/health").json()["configured"] is False
    assert client.put("/api/settings/demo", json={"on": True}).json() == {"mock_mode": True}
    health = client.get("/api/health").json()
    assert health["configured"] is True and health["mock_mode"] is True
    assert "WUSHILAND_MOCK=1" in settings_file.read_text()
    r = client.post("/api/chat", json={"messages": [{"role": "user", "content": "Plan the week of Nov 16"}]})
    assert r.status_code == 200
    client.put("/api/settings/demo", json={"on": False})
    assert client.get("/api/health").json()["configured"] is False


@pytest.mark.parametrize("prompt", [
    "Give me 5 fresh post ideas for next week, each with a short reason.",
    "Look at next week's events. How can we work with them and invite people to stop by before or after?",
    "Suggest ways to celebrate Asian culture and give back to the Pittsburgh community this season.",
])
def test_every_new_starter_prompt_has_a_demo_answer(prompt):
    body = client.post("/api/chat", json={"messages": [{"role": "user", "content": prompt}]}).json()
    assert "Draft copy:" in body["answer"] and body["trace"]
    assert "starter prompts" not in body["answer"]


def test_quit_is_only_for_the_packaged_app(monkeypatch):
    assert client.post("/api/quit", json={"confirm": True}).status_code == 404
    assert client.post("/api/quit", json={}).status_code == 422
    started = []
    monkeypatch.setattr(paths, "FROZEN", True)
    monkeypatch.setattr("threading.Timer", lambda *a, **k: type("T", (), {"start": lambda self: started.append(1)})())
    assert client.post("/api/quit", json={"confirm": True}).status_code == 200
    assert started == [1]


def test_mac_app_keeps_data_in_the_home_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    try:
        importlib.reload(paths)
        root = tmp_path / "home" / "Wushiland Planner"
        assert paths.MAC_APP and paths.DATA_DIR == root / "data" and paths.ENV_PATH == root / ".env"
        assert paths.OUTPUT_DIR == root / "outputs" / "concepts"
        assert paths.WEB_DIR == tmp_path / "web" and paths.STARTER_DIR == tmp_path / "starter_data"
    finally:
        monkeypatch.undo()
        importlib.reload(paths)
    assert not paths.FROZEN


def test_starter_data_is_copied_once_and_never_over_existing_files(monkeypatch, tmp_path):
    starter, data = tmp_path / "starter", tmp_path / "data"
    starter.mkdir()
    (starter / "rules.json").write_text("starter")
    monkeypatch.setattr(paths, "STARTER_DIR", starter)
    monkeypatch.setattr(paths, "DATA_DIR", data)
    launcher.seed_data()
    assert (data / "rules.json").read_text() == "starter"
    (data / "rules.json").write_text("edited by the client")
    launcher.seed_data()
    assert (data / "rules.json").read_text() == "edited by the client"
