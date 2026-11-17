"""Accounts, logins, chats and saved concept images.

By default this is one SQLite file, planner.db, next to data/ and outputs/. Set WUSHILAND_DATABASE_URL to use another
database (for example Postgres once the planner is hosted). The code goes through SQLAlchemy, so nothing else changes.

Tables are created on first use. A later change to an existing table needs a migration (Alembic), because
create_all only adds tables that are missing.
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, Integer, String, Text, create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

import paths


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def aware(dt: datetime) -> datetime:
    """SQLite hands datetimes back without a time zone. They are stored in UTC, so say so."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def new_id() -> str:
    return uuid.uuid4().hex


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    username: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LoginSession(Base):
    """A signed-in browser. Only a hash of the cookie's token is stored, so a copied database can't sign anyone in."""

    __tablename__ = "login_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (Index("ix_conversations_user_updated", "user_id", "updated_at"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Message(Base):
    """One chat message. The integer id keeps messages in order even when two share a timestamp."""

    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    trace: Mapped[list | None] = mapped_column(JSON, nullable=True)  # "How this was decided", kept for old chats
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ConceptImage(Base):
    """A generated concept. The PNG is a file in outputs/concepts/; this row says whose it is and how it was made."""

    __tablename__ = "concept_images"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    message_id: Mapped[int | None] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), index=True, nullable=True)
    filename: Mapped[str] = mapped_column(String(255))
    details: Mapped[dict] = mapped_column(JSON)  # image_prompt, style, format, size, warnings, trace
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---------- engine ----------

_engine: Engine | None = None
_sessions: sessionmaker[Session] | None = None


def database_url() -> str:
    return os.getenv("WUSHILAND_DATABASE_URL") or f"sqlite:///{paths.DB_PATH}"


def _sqlite_pragmas(conn, _record) -> None:
    cur = conn.cursor()
    cur.execute("PRAGMA foreign_keys=ON")  # SQLite ignores ON DELETE CASCADE without this
    cur.close()


def engine() -> Engine:
    global _engine, _sessions
    if _engine is None:
        url = database_url()
        if url.startswith("sqlite"):
            if url == f"sqlite:///{paths.DB_PATH}":
                paths.DB_PATH.parent.mkdir(parents=True, exist_ok=True)  # the Mac home folder may not exist yet
            _engine = create_engine(url, connect_args={"check_same_thread": False, "timeout": 15})
            event.listen(_engine, "connect", _sqlite_pragmas)
        else:
            _engine = create_engine(url, pool_pre_ping=True)
        Base.metadata.create_all(_engine)
        _sessions = sessionmaker(_engine, expire_on_commit=False)
    return _engine


def session() -> Session:
    engine()
    assert _sessions is not None
    return _sessions()


def reset() -> None:
    """Forget the engine, so the next call opens WUSHILAND_DATABASE_URL afresh (tests use this)."""
    global _engine, _sessions
    if _engine is not None:
        _engine.dispose()
    _engine = _sessions = None
