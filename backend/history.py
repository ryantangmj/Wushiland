"""Each person's chats and the concept images made from them.

Every function takes the signed-in user's id and only ever touches that user's rows. Asking for someone else's chat
or image looks exactly like asking for one that doesn't exist.
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

import db
import paths
from db import ConceptImage, Conversation, Message

MAX_TITLE = 60
MODEL_HISTORY = 50  # most recent messages sent to the model with each question


class NotFound(LookupError):
    pass


# ---------- shapes sent to the browser ----------

def _conversation(c: Conversation) -> dict:
    return {"id": c.id, "title": c.title, "created_at": db.aware(c.created_at).isoformat(),
            "updated_at": db.aware(c.updated_at).isoformat()}


def image_dict(img: ConceptImage) -> dict:
    return {"id": img.id, "url": f"/api/images/{img.id}", "message_id": img.message_id,
            "created_at": db.aware(img.created_at).isoformat(), "layers": [], **img.details,
            "editable": "layers" in img.details}  # images made before the editor have their words baked in


def _message(m: Message, images: list[dict]) -> dict:
    return {"id": m.id, "role": m.role, "content": m.content, "trace": m.trace or [],
            "created_at": db.aware(m.created_at).isoformat(), "images": images}


def title_from(text: str) -> str:
    words = " ".join(text.split())
    return words if len(words) <= MAX_TITLE else words[: MAX_TITLE - 1].rstrip() + "…"


# ---------- reading ----------

def _owned(s: Session, user_id: str, conversation_id: str) -> Conversation:
    conv = s.get(Conversation, conversation_id)
    if conv is None or conv.user_id != user_id:
        raise NotFound(conversation_id)
    return conv


def list_conversations(user_id: str) -> list[dict]:
    with db.session() as s:
        rows = s.scalars(select(Conversation).where(Conversation.user_id == user_id)
                         .order_by(Conversation.updated_at.desc()))
        return [_conversation(c) for c in rows]


def get_conversation(user_id: str, conversation_id: str) -> dict:
    with db.session() as s:
        conv = _owned(s, user_id, conversation_id)
        messages = list(s.scalars(select(Message).where(Message.conversation_id == conv.id).order_by(Message.id)))
        images: dict[int, list[dict]] = {}
        if messages:
            rows = s.scalars(select(ConceptImage).where(ConceptImage.message_id.in_([m.id for m in messages]))
                             .order_by(ConceptImage.created_at))
            for img in rows:
                images.setdefault(img.message_id, []).append(image_dict(img))
        return {**_conversation(conv), "messages": [_message(m, images.get(m.id, [])) for m in messages]}


def history_for_model(user_id: str, conversation_id: str | None) -> list[dict]:
    """The earlier messages of a chat as {role, content}, newest last, for the model."""
    if conversation_id is None:
        return []
    with db.session() as s:
        conv = _owned(s, user_id, conversation_id)
        rows = s.scalars(select(Message).where(Message.conversation_id == conv.id)
                         .order_by(Message.id.desc()).limit(MODEL_HISTORY - 1))
        return [{"role": m.role, "content": m.content} for m in reversed(list(rows))]


# ---------- writing ----------

def save_turn(user_id: str, conversation_id: str | None, question: str, answer: str, trace: list[dict]) -> dict:
    """Store a question and its answer, starting a new chat if there is no conversation_id yet.
    Only called once the answer exists, so a failed request leaves no half-finished turn behind."""
    with db.session() as s:
        if conversation_id is None:
            conv = Conversation(user_id=user_id, title=title_from(question))
            s.add(conv)
            s.flush()
        else:
            conv = _owned(s, user_id, conversation_id)
        asked = Message(conversation_id=conv.id, role="user", content=question)
        s.add(asked)
        s.flush()  # gives the question the lower id, so it always sorts first
        answered = Message(conversation_id=conv.id, role="assistant", content=answer, trace=trace)
        s.add(answered)
        conv.updated_at = db.utcnow()
        s.commit()
        return {"conversation": _conversation(conv), "user_message_id": asked.id, "message_id": answered.id}


def rename(user_id: str, conversation_id: str, title: str) -> dict:
    with db.session() as s:
        conv = _owned(s, user_id, conversation_id)
        conv.title = title_from(title)
        s.commit()
        return _conversation(conv)


def _image_paths(s: Session, query) -> list[Path]:
    return [paths.OUTPUT_DIR / img.filename for img in s.scalars(query)]


def _unlink(files: list[Path]) -> None:
    for f in files:
        f.unlink(missing_ok=True)


def delete_conversation(user_id: str, conversation_id: str) -> None:
    """Remove a chat, its messages, and its concept images (rows and PNG files)."""
    with db.session() as s:
        conv = _owned(s, user_id, conversation_id)
        files = _image_paths(s, select(ConceptImage).join(Message, ConceptImage.message_id == Message.id)
                             .where(Message.conversation_id == conv.id))
        s.delete(conv)  # the database removes its messages and image rows
        s.commit()
    _unlink(files)


def delete_user_files(s: Session, user_id: str) -> None:
    """Delete the PNG files of every concept a user made (their rows go with the account)."""
    _unlink(_image_paths(s, select(ConceptImage).where(ConceptImage.user_id == user_id)))


# ---------- concept images ----------

def check_message(user_id: str, message_id: int | None) -> None:
    """Make sure a concept will be attached to one of this user's own assistant messages, before any paid call."""
    if message_id is None:
        return
    with db.session() as s:
        msg = s.get(Message, message_id)
        conv = s.get(Conversation, msg.conversation_id) if msg else None
        if conv is None or conv.user_id != user_id or msg.role != "assistant":
            raise NotFound(str(message_id))


def save_image(user_id: str, message_id: int | None, filename: str, details: dict) -> dict:
    with db.session() as s:
        img = ConceptImage(user_id=user_id, message_id=message_id, filename=filename, details=details)
        s.add(img)
        if message_id is not None:
            msg = s.get(Message, message_id)
            conv = s.get(Conversation, msg.conversation_id) if msg else None
            if conv is not None:
                conv.updated_at = db.utcnow()
        s.commit()
        return image_dict(img)


def image_details(user_id: str, image_id: str) -> dict:
    with db.session() as s:
        img = s.get(ConceptImage, image_id)
        if img is None or img.user_id != user_id:
            raise NotFound(image_id)
        return dict(img.details)


def update_layers(user_id: str, image_id: str, layers: list[dict]) -> dict:
    """Save edited text and logo layers. The background file never changes."""
    with db.session() as s:
        img = s.get(ConceptImage, image_id)
        if img is None or img.user_id != user_id:
            raise NotFound(image_id)
        img.details = {**img.details, "layers": layers}  # a new dict, so SQLAlchemy sees the JSON change
        s.commit()
        return image_dict(img)


def image_file(user_id: str, image_id: str) -> Path:
    with db.session() as s:
        img = s.get(ConceptImage, image_id)
        if img is None or img.user_id != user_id:
            raise NotFound(image_id)
        path = paths.OUTPUT_DIR / img.filename
    if not path.is_file():
        raise NotFound(image_id)
    return path
