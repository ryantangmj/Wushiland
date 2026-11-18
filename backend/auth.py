"""Accounts and sign-in. The admin creates every account; there is no public sign-up.

The first person to open a fresh planner creates the admin account. The admin then creates an account with a
temporary password for each staff member, who must choose their own password when they first sign in.

Passwords are hashed with scrypt (Python's standard library). A sign-in is a random token in an HttpOnly cookie;
the database keeps only its SHA-256 hash.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
from datetime import timedelta

from sqlalchemy import delete, func, select

import db
import history
from db import LoginSession, User

COOKIE = "wushiland_session"
SESSION_DAYS = 30
USERNAME_PATTERN = re.compile(r"^[a-z0-9_.-]{3,40}$")
MIN_PASSWORD = 8
MAX_PASSWORD = 200
_N, _R, _P = 2**14, 8, 1  # scrypt cost: about 16 MB and a few tens of milliseconds per check


class AuthError(ValueError):
    """A problem that is safe to show the user. `status` is the HTTP status to return."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


# ---------- passwords and tokens ----------

def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return f"scrypt${_N}${_R}${_P}${base64.b64encode(salt).decode()}${base64.b64encode(digest).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, n, r, p, salt, digest = stored.split("$")
        if algo != "scrypt":
            return False
        expected = base64.b64decode(digest)
        got = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p),
                             dklen=len(expected))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(got, expected)


_DUMMY_HASH = hash_password(secrets.token_hex(16))  # checked for unknown usernames, so timing doesn't reveal them


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _clean_username(username: str) -> str:
    name = username.strip().lower()
    if not USERNAME_PATTERN.match(name):
        raise AuthError("Usernames are 3-40 characters: lowercase letters, digits, dots, dashes and underscores.")
    return name


def _check_password(password: str) -> None:
    if len(password) < MIN_PASSWORD:
        raise AuthError(f"Passwords need at least {MIN_PASSWORD} characters.")
    if len(password) > MAX_PASSWORD:
        raise AuthError(f"Passwords can be at most {MAX_PASSWORD} characters.")


def public(user: User) -> dict:
    return {"id": user.id, "username": user.username, "is_admin": user.is_admin,
            "must_change_password": user.must_change_password, "created_at": db.aware(user.created_at).isoformat()}


# ---------- sessions ----------

def _start_session(s, user: User) -> str:
    token = secrets.token_urlsafe(32)
    s.add(LoginSession(token_hash=_token_hash(token), user_id=user.id, expires_at=db.utcnow() + timedelta(days=SESSION_DAYS)))
    return token


def user_for_token(token: str | None) -> dict | None:
    """The signed-in user for a cookie token, or None if it is missing, unknown or expired."""
    if not token:
        return None
    with db.session() as s:
        row = s.get(LoginSession, _token_hash(token))
        if row is None:
            return None
        if db.aware(row.expires_at) <= db.utcnow():
            s.delete(row)
            s.commit()
            return None
        user = s.get(User, row.user_id)
        return public(user) if user else None


def logout(token: str | None) -> None:
    if token:
        with db.session() as s:
            s.execute(delete(LoginSession).where(LoginSession.token_hash == _token_hash(token)))
            s.commit()


# ---------- first run and sign-in ----------

def needs_setup() -> bool:
    with db.session() as s:
        return s.scalar(select(func.count()).select_from(User)) == 0


def setup_admin(username: str, password: str) -> tuple[dict, str]:
    """Create the first account (the admin) and sign it in. Only works while there are no accounts."""
    name = _clean_username(username)
    _check_password(password)
    with db.session() as s:
        if s.scalar(select(func.count()).select_from(User)):
            raise AuthError("The admin account already exists. Sign in instead.", 409)
        user = User(username=name, password_hash=hash_password(password), is_admin=True)
        s.add(user)
        s.flush()
        token = _start_session(s, user)
        s.commit()
        return public(user), token


def login(username: str, password: str) -> tuple[dict, str]:
    with db.session() as s:
        user = s.scalar(select(User).where(User.username == username.strip().lower()))
        if not verify_password(password, user.password_hash if user else _DUMMY_HASH) or user is None:
            raise AuthError("That username and password don't match.", 401)
        token = _start_session(s, user)
        s.commit()
        return public(user), token


def change_password(user_id: str, current: str, new: str, keep_token: str | None) -> dict:
    """Change your own password. Signs out every other browser, keeping this one."""
    _check_password(new)
    with db.session() as s:
        user = s.get(User, user_id)
        if user is None or not verify_password(current, user.password_hash):
            raise AuthError("Your current password isn't right.", 400)
        if current == new:
            raise AuthError("Choose a password different from the current one.")
        user.password_hash = hash_password(new)
        user.must_change_password = False
        keep = _token_hash(keep_token) if keep_token else ""
        s.execute(delete(LoginSession).where(LoginSession.user_id == user_id, LoginSession.token_hash != keep))
        s.commit()
        return public(user)


# ---------- admin: accounts for everyone else ----------

def list_users() -> list[dict]:
    with db.session() as s:
        return [public(u) for u in s.scalars(select(User).order_by(User.username))]


def create_user(username: str, password: str, is_admin: bool = False) -> dict:
    """A new account with a temporary password. Its owner must choose a new password at first sign-in."""
    name = _clean_username(username)
    _check_password(password)
    with db.session() as s:
        if s.scalar(select(User).where(User.username == name)):
            raise AuthError(f"The username '{name}' is taken.", 409)
        user = User(username=name, password_hash=hash_password(password), is_admin=is_admin, must_change_password=True)
        s.add(user)
        s.commit()
        return public(user)


def reset_password(user_id: str, password: str) -> dict:
    """Give someone a new temporary password and sign them out everywhere."""
    _check_password(password)
    with db.session() as s:
        user = s.get(User, user_id)
        if user is None:
            raise AuthError("No such account.", 404)
        user.password_hash = hash_password(password)
        user.must_change_password = True
        s.execute(delete(LoginSession).where(LoginSession.user_id == user_id))
        s.commit()
        return public(user)


def delete_user(acting_user_id: str, user_id: str) -> None:
    """Remove an account with its chats and concept images. Admins can't remove themselves."""
    if acting_user_id == user_id:
        raise AuthError("You can't remove your own account.")
    with db.session() as s:
        user = s.get(User, user_id)
        if user is None:
            raise AuthError("No such account.", 404)
        history.delete_user_files(s, user_id)
        s.delete(user)  # the database removes their sessions, chats, messages and image rows
        s.commit()
