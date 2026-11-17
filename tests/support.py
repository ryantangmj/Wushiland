"""Signed-in test clients. Every /api route except health and sign-in needs an account."""

from __future__ import annotations

from fastapi.testclient import TestClient

import auth
from main import app

ADMIN = ("testadmin", "admin-password-1")


def signed_in_client(username: str = ADMIN[0], password: str = ADMIN[1], is_admin: bool = True) -> TestClient:
    """A client signed in as this account, creating the account (with its password already chosen) if needed."""
    if not any(u["username"] == username for u in auth.list_users()):
        user = auth.create_user(username, "temporary-pass", is_admin=is_admin)
        client = TestClient(app)
        client.post("/api/auth/login", json={"username": username, "password": "temporary-pass"})
        r = client.post("/api/auth/password", json={"current_password": "temporary-pass", "new_password": password})
        assert r.status_code == 200, r.text
        assert user["username"] == username
    client = TestClient(app)
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return client
