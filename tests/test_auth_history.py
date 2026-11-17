import os
import sys
from datetime import timedelta
from pathlib import Path

os.environ["WUSHILAND_MOCK"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import agent  # noqa: E402
import auth  # noqa: E402
import db  # noqa: E402
import paths  # noqa: E402
from main import app  # noqa: E402
from support import signed_in_client  # noqa: E402

admin = signed_in_client()


@pytest.fixture
def fresh_db(tmp_path, monkeypatch):
    """An empty database, as on the very first launch."""
    monkeypatch.setenv("WUSHILAND_DATABASE_URL", f"sqlite:///{tmp_path / 'fresh.db'}")
    db.reset()
    yield
    monkeypatch.undo()
    db.reset()


@pytest.fixture(autouse=True)
def _tmp_outputs(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "OUTPUT_DIR", tmp_path / "out")


def staff(name: str) -> TestClient:
    return signed_in_client(name, "staff-password-1", is_admin=False)


# ---------- passwords and sign-in ----------

def test_passwords_are_hashed_and_checked():
    stored = auth.hash_password("correct horse")
    assert "correct horse" not in stored and stored.startswith("scrypt$")
    assert auth.verify_password("correct horse", stored)
    assert not auth.verify_password("wrong horse", stored)
    assert not auth.verify_password("x", "garbage")


def test_everything_but_health_and_sign_in_needs_an_account():
    anon = TestClient(app)
    assert anon.get("/api/health").status_code == 200
    assert anon.get("/api/auth/status").json()["user"] is None
    for method, path in [("get", "/api/rules"), ("post", "/api/chat"), ("get", "/api/conversations"),
                         ("get", "/api/assets"), ("get", "/api/images/abc"), ("get", "/api/settings")]:
        assert getattr(anon, method)(path).status_code == 401, path


def test_first_launch_makes_the_admin_once(fresh_db):
    anon = TestClient(app)
    assert anon.get("/api/auth/status").json() == {"needs_setup": True, "user": None}
    assert anon.post("/api/auth/setup", json={"username": "x", "password": "long-enough"}).status_code == 400
    assert anon.post("/api/auth/setup", json={"username": "owner", "password": "short"}).status_code == 400
    r = anon.post("/api/auth/setup", json={"username": " Owner ", "password": "long-enough"})
    assert r.status_code == 201 and r.json()["user"]["is_admin"] is True and r.json()["user"]["username"] == "owner"
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert anon.get("/api/rules").status_code == 200  # signed in straight away
    assert anon.get("/api/auth/status").json()["needs_setup"] is False
    again = TestClient(app).post("/api/auth/setup", json={"username": "intruder", "password": "long-enough"})
    assert again.status_code == 409


def test_login_logout_and_wrong_password():
    c = TestClient(app)
    assert c.post("/api/auth/login", json={"username": "testadmin", "password": "nope"}).status_code == 401
    assert c.post("/api/auth/login", json={"username": "nobody", "password": "nope"}).status_code == 401
    assert c.post("/api/auth/login", json={"username": "TestAdmin", "password": "admin-password-1"}).status_code == 200
    assert c.get("/api/rules").status_code == 200
    c.post("/api/auth/logout")
    assert c.get("/api/rules").status_code == 401


def test_expired_session_is_refused(monkeypatch):
    c = signed_in_client()
    real_now = db.utcnow
    monkeypatch.setattr(db, "utcnow", lambda: real_now() + timedelta(days=auth.SESSION_DAYS + 1))
    assert c.get("/api/rules").status_code == 401


# ---------- the admin creates accounts ----------

def test_admin_creates_an_account_and_its_owner_must_pick_a_password():
    r = admin.post("/api/users", json={"username": "newstaff", "password": "temp-pass-1"})
    assert r.status_code == 201 and r.json()["must_change_password"] is True and r.json()["is_admin"] is False
    assert admin.post("/api/users", json={"username": "newstaff", "password": "temp-pass-1"}).status_code == 409

    c = TestClient(app)
    body = c.post("/api/auth/login", json={"username": "newstaff", "password": "temp-pass-1"}).json()
    assert body["user"]["must_change_password"] is True
    assert c.get("/api/rules").status_code == 403
    bad = c.post("/api/auth/password", json={"current_password": "wrong", "new_password": "mine-now-1"})
    assert bad.status_code == 400
    ok = c.post("/api/auth/password", json={"current_password": "temp-pass-1", "new_password": "mine-now-1"})
    assert ok.status_code == 200 and ok.json()["user"]["must_change_password"] is False
    assert c.get("/api/rules").status_code == 200  # this browser stays signed in


def test_staff_cannot_manage_accounts_or_ai_settings():
    s = staff("plainstaff")
    assert s.get("/api/users").status_code == 403
    assert s.post("/api/users", json={"username": "sneaky", "password": "temp-pass-1"}).status_code == 403
    assert s.get("/api/settings").status_code == 403
    assert s.put("/api/settings/demo", json={"on": False}).status_code == 403
    assert s.get("/api/rules").status_code == 200  # brand tools stay open to the team


def test_reset_password_signs_the_person_out():
    s = staff("forgetful")
    uid = next(u["id"] for u in admin.get("/api/users").json()["users"] if u["username"] == "forgetful")
    assert admin.post(f"/api/users/{uid}/password", json={"password": "fresh-temp-1"}).status_code == 200
    assert s.get("/api/rules").status_code == 401
    c = TestClient(app)
    assert c.post("/api/auth/login", json={"username": "forgetful", "password": "fresh-temp-1"}).json()["user"]["must_change_password"]


def test_admin_cannot_remove_themselves_and_removing_staff_removes_their_chats():
    me = admin.get("/api/auth/status").json()["user"]
    assert admin.delete(f"/api/users/{me['id']}").status_code == 400
    s = staff("leaver")
    conv = s.post("/api/chat", json={"message": "Plan the week of Nov 16"}).json()["conversation"]["id"]
    img = s.post("/api/concept-image", json={"post_idea": "Warm tea"}).json()
    file = paths.OUTPUT_DIR / os.listdir(paths.OUTPUT_DIR)[0]
    uid = next(u["id"] for u in admin.get("/api/users").json()["users"] if u["username"] == "leaver")
    assert admin.delete(f"/api/users/{uid}").status_code == 200
    assert s.get("/api/rules").status_code == 401
    with db.session() as session:
        assert session.get(db.Conversation, conv) is None and session.get(db.ConceptImage, img["id"]) is None
    assert not file.exists()


# ---------- chat history ----------

def test_a_chat_is_kept_and_its_history_goes_back_to_the_model(monkeypatch):
    s = staff("historian")
    first = s.post("/api/chat", json={"message": "Plan the week of Nov 16"}).json()
    conv = first["conversation"]
    assert conv["title"] == "Plan the week of Nov 16"
    assert first["message_id"] > first["user_message_id"]

    seen = []
    real_run = agent.run
    monkeypatch.setattr(agent, "run", lambda messages: seen.append(messages) or real_run(messages))
    s.post("/api/chat", json={"message": "Make a BOGO post", "conversation_id": conv["id"]})
    assert [m["role"] for m in seen[0]] == ["user", "assistant", "user"]
    assert seen[0][0]["content"] == "Plan the week of Nov 16" and seen[0][-1]["content"] == "Make a BOGO post"

    full = s.get(f"/api/conversations/{conv['id']}").json()
    assert [m["role"] for m in full["messages"]] == ["user", "assistant", "user", "assistant"]
    assert full["messages"][1]["trace"][0]["tool"] == "get_week_context"  # "How this was decided" survives
    listed = s.get("/api/conversations").json()["conversations"]
    assert listed[0]["id"] == conv["id"]


def test_failed_answer_saves_nothing(monkeypatch):
    import llm
    s = staff("unlucky")

    def boom(_):
        raise llm.LLMError("down")
    monkeypatch.setattr(agent, "run", boom)
    assert s.post("/api/chat", json={"message": "hello"}).status_code == 502
    assert s.get("/api/conversations").json()["conversations"] == []


def test_people_only_see_their_own_chats_and_images():
    a, b = staff("alice"), staff("bob")
    chat = a.post("/api/chat", json={"message": "Plan the week of Nov 16"}).json()
    conv, msg = chat["conversation"]["id"], chat["message_id"]
    img = a.post("/api/concept-image", json={"post_idea": "Warm tea", "message_id": msg}).json()
    assert b.get("/api/conversations").json()["conversations"] == []
    assert b.get(f"/api/conversations/{conv}").status_code == 404
    assert b.post("/api/chat", json={"message": "hi", "conversation_id": conv}).status_code == 404
    assert b.patch(f"/api/conversations/{conv}", json={"title": "mine"}).status_code == 404
    assert b.delete(f"/api/conversations/{conv}").status_code == 404
    assert b.get(img["url"]).status_code == 404
    assert b.post("/api/concept-image", json={"post_idea": "x", "message_id": msg}).status_code == 404
    assert a.get(img["url"]).status_code == 200


def test_concept_images_come_back_with_their_chat_and_go_when_it_is_deleted():
    s = staff("designer")
    chat = s.post("/api/chat", json={"message": "Make a BOGO post"}).json()
    conv, msg = chat["conversation"]["id"], chat["message_id"]
    assert s.post("/api/concept-image", json={"post_idea": "x", "message_id": chat["user_message_id"]}).status_code == 404
    img = s.post("/api/concept-image", json={"post_idea": "Warm tea", "message_id": msg}).json()
    assert img["message_id"] == msg and img["image_prompt"] and img["trace"]

    saved = s.get(f"/api/conversations/{conv}").json()["messages"][1]["images"]
    assert [i["id"] for i in saved] == [img["id"]]
    file = paths.OUTPUT_DIR / os.listdir(paths.OUTPUT_DIR)[0]
    assert file.is_file()

    renamed = s.patch(f"/api/conversations/{conv}", json={"title": "  BOGO   ideas "}).json()
    assert renamed["title"] == "BOGO ideas"
    assert s.delete(f"/api/conversations/{conv}").status_code == 200
    assert s.get(f"/api/conversations/{conv}").status_code == 404
    assert s.get(img["url"]).status_code == 404 and not file.exists()


def test_long_first_message_makes_a_short_title():
    s = staff("talker")
    title = s.post("/api/chat", json={"message": "Plan the week of Nov 16 " + "please " * 30}).json()["conversation"]["title"]
    assert len(title) <= 60 and title.endswith("…")
