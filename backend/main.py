"""FastAPI app for the Wushiland static-content planner POC.

Run from this folder:  uvicorn main:app --reload
"""

from __future__ import annotations

import os
import threading
from datetime import date
from typing import Any, Literal

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware

import paths  # noqa: E402

load_dotenv(paths.ENV_PATH)  # real environment variables win over .env

import agent  # noqa: E402
import assets  # noqa: E402
import auth  # noqa: E402
import calendars  # noqa: E402
import concept  # noqa: E402
import history  # noqa: E402
import image_gen  # noqa: E402
import llm  # noqa: E402
import settings  # noqa: E402
from context import (  # noqa: E402
    GUIDE_PATHS, add_rule, list_rules, placeholder_data_active, read_guide, remove_rule, update_rule, write_guide,
)

app = FastAPI(title="Wushiland Static-Content Planner (POC)")

# Every /api route needs a signed-in user except these, so a new route is private unless it is added here.
PUBLIC_API = {"/api/health", "/api/auth/status", "/api/auth/setup", "/api/auth/login", "/api/auth/logout"}
# A user with a temporary password may only do these until they choose their own.
PASSWORD_CHANGE_API = {"/api/auth/password"}


async def require_login(request: Request, call_next):
    path = request.url.path
    if request.method == "OPTIONS" or not path.startswith("/api/") or path in PUBLIC_API:
        return await call_next(request)
    user = await run_in_threadpool(auth.user_for_token, request.cookies.get(auth.COOKIE))
    if user is None:
        return JSONResponse(status_code=401, content={"detail": "Please sign in."})
    if user["must_change_password"] and path not in PASSWORD_CHANGE_API:
        return JSONResponse(status_code=403, content={"detail": "Choose a new password first."})
    request.state.user = user
    return await call_next(request)


# Added before CORS, so CORS wraps it and a 401 still carries CORS headers.
app.add_middleware(BaseHTTPMiddleware, dispatch=require_login)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
    allow_credentials=True,
)


def current_user(request: Request) -> dict:
    return request.state.user


def admin_user(user: dict = Depends(current_user)) -> dict:
    if not user["is_admin"]:
        raise HTTPException(status_code=403, detail="Only the admin can do that.")
    return user


def _set_session_cookie(request: Request, response: Response, token: str) -> None:
    response.set_cookie(
        auth.COOKIE, token, max_age=auth.SESSION_DAYS * 86400, httponly=True, samesite="lax", path="/",
        # Hosted behind HTTPS: browsers must only send the cookie over HTTPS.
        secure=request.url.scheme == "https" or os.getenv("WUSHILAND_SECURE_COOKIES") == "1",
    )


def _auth_error(e: auth.AuthError) -> HTTPException:
    return HTTPException(status_code=e.status, detail=str(e))


# ---------- accounts and sign-in ----------

class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=auth.MAX_PASSWORD)


@app.get("/api/auth/status")
def auth_status(request: Request) -> dict:
    """Public: whether the first admin account still has to be made, and who is signed in (if anyone)."""
    return {"needs_setup": auth.needs_setup(), "user": auth.user_for_token(request.cookies.get(auth.COOKIE))}


@app.post("/api/auth/setup", status_code=201)
def auth_setup(body: Credentials, request: Request, response: Response) -> dict:
    try:
        user, token = auth.setup_admin(body.username, body.password)
    except auth.AuthError as e:
        raise _auth_error(e) from None
    _set_session_cookie(request, response, token)
    return {"user": user}


@app.post("/api/auth/login")
def auth_login(body: Credentials, request: Request, response: Response) -> dict:
    try:
        user, token = auth.login(body.username, body.password)
    except auth.AuthError as e:
        raise _auth_error(e) from None
    _set_session_cookie(request, response, token)
    return {"user": user}


@app.post("/api/auth/logout")
def auth_logout(request: Request, response: Response) -> dict:
    auth.logout(request.cookies.get(auth.COOKIE))
    response.delete_cookie(auth.COOKIE, path="/")
    return {"signed_out": True}


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=auth.MAX_PASSWORD)
    new_password: str = Field(min_length=1, max_length=auth.MAX_PASSWORD)


@app.post("/api/auth/password")
def auth_password(body: PasswordChange, request: Request, user: dict = Depends(current_user)) -> dict:
    try:
        updated = auth.change_password(user["id"], body.current_password, body.new_password,
                                       request.cookies.get(auth.COOKIE))
    except auth.AuthError as e:
        raise _auth_error(e) from None
    return {"user": updated}


class NewUser(Credentials):
    is_admin: bool = False


class PasswordReset(BaseModel):
    password: str = Field(min_length=1, max_length=auth.MAX_PASSWORD)


@app.get("/api/users")
def users_list(_: dict = Depends(admin_user)) -> dict:
    return {"users": auth.list_users()}


@app.post("/api/users", status_code=201)
def users_create(body: NewUser, _: dict = Depends(admin_user)) -> dict:
    try:
        return auth.create_user(body.username, body.password, body.is_admin)
    except auth.AuthError as e:
        raise _auth_error(e) from None


@app.post("/api/users/{user_id}/password")
def users_reset_password(user_id: str, body: PasswordReset, _: dict = Depends(admin_user)) -> dict:
    try:
        return auth.reset_password(user_id, body.password)
    except auth.AuthError as e:
        raise _auth_error(e) from None


@app.delete("/api/users/{user_id}")
def users_delete(user_id: str, admin: dict = Depends(admin_user)) -> dict:
    try:
        auth.delete_user(admin["id"], user_id)
    except auth.AuthError as e:
        raise _auth_error(e) from None
    return {"removed": user_id}


# ---------- chats ----------

CONVERSATION_ID = r"^[0-9a-f]{32}$"


class ChatRequest(BaseModel):
    conversation_id: str | None = Field(default=None, pattern=CONVERSATION_ID)  # None starts a new chat
    message: str = Field(min_length=1, max_length=8000)

    @field_validator("message")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("message must not be blank")
        return v.strip()


class TraceItem(BaseModel):
    tool: str
    arguments: dict[str, Any]
    result: Any


class ConversationOut(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str


class ChatResponse(BaseModel):
    conversation: ConversationOut
    user_message_id: int
    message_id: int
    answer: str
    trace: list[TraceItem]
    placeholder_data_active: bool


@app.exception_handler(RequestValidationError)
async def readable_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    parts = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err["loc"] if p != "body")
        parts.append(f"{loc}: {err['msg']}" if loc else err["msg"])
    return JSONResponse(status_code=422, content={"detail": "Invalid request. " + "; ".join(parts)})


def _no_chat(conversation_id: str) -> HTTPException:
    return HTTPException(status_code=404, detail=f"No chat with id '{conversation_id}'.")


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest, user: dict = Depends(current_user)) -> ChatResponse:
    """Answer one question. The server keeps the chat, so the browser sends only the new message."""
    try:
        earlier = history.history_for_model(user["id"], req.conversation_id)
    except history.NotFound:
        raise _no_chat(req.conversation_id or "") from None
    try:
        answer, trace = agent.run([*earlier, {"role": "user", "content": req.message}])
    except llm.MissingAPIKey as e:
        raise HTTPException(status_code=503, detail=str(e)) from None
    except llm.LLMError as e:
        raise HTTPException(status_code=502, detail=str(e)) from None
    try:
        saved = history.save_turn(user["id"], req.conversation_id, req.message, answer, trace)
    except history.NotFound:  # deleted in another tab while the answer was being written
        raise _no_chat(req.conversation_id or "") from None
    return ChatResponse(**saved, answer=answer, trace=trace, placeholder_data_active=placeholder_data_active())


@app.get("/api/conversations")
def conversations_list(user: dict = Depends(current_user)) -> dict:
    return {"conversations": history.list_conversations(user["id"])}


@app.get("/api/conversations/{conversation_id}")
def conversation_get(conversation_id: str, user: dict = Depends(current_user)) -> dict:
    try:
        return history.get_conversation(user["id"], conversation_id)
    except history.NotFound:
        raise _no_chat(conversation_id) from None


class ConversationEdit(BaseModel):
    title: str = Field(min_length=1, max_length=200)

    @field_validator("title")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("title must not be blank")
        return v


@app.patch("/api/conversations/{conversation_id}")
def conversation_rename(conversation_id: str, body: ConversationEdit, user: dict = Depends(current_user)) -> dict:
    try:
        return history.rename(user["id"], conversation_id, body.title)
    except history.NotFound:
        raise _no_chat(conversation_id) from None


@app.delete("/api/conversations/{conversation_id}")
def conversation_delete(conversation_id: str, user: dict = Depends(current_user)) -> dict:
    try:
        history.delete_conversation(user["id"], conversation_id)
    except history.NotFound:
        raise _no_chat(conversation_id) from None
    return {"removed": conversation_id}


@app.get("/api/rules")
def rules() -> dict:
    return list_rules()


class RuleIn(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9_]{2,40}$")
    description: str = Field(min_length=1, max_length=500)
    level: Literal["must", "guideline"] = "guideline"


@app.post("/api/rules", status_code=201)
def create_rule(rule: RuleIn) -> dict:
    try:
        return add_rule(rule.id, rule.description, rule.level)
    except ValueError as e:
        raise HTTPException(status_code=409 if "already exists" in str(e) else 400, detail=str(e)) from None


class RuleEdit(BaseModel):
    description: str = Field(min_length=1, max_length=500)
    level: Literal["must", "guideline"] | None = None


@app.put("/api/rules/{rule_id}")
def edit_rule(rule_id: str, body: RuleEdit) -> dict:
    try:
        return update_rule(rule_id, body.description, body.level)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"No rule with id '{rule_id}'.") from None
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from None


@app.delete("/api/rules/{rule_id}")
def delete_rule(rule_id: str) -> dict:
    try:
        remove_rule(rule_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"No rule with id '{rule_id}'.") from None
    return {"removed": rule_id}


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "mock_mode": agent.mock_mode(),
        "placeholder_data_active": placeholder_data_active(),
        "configured": agent.mock_mode() or bool(os.getenv("OPENAI_API_KEY") and llm.model_name()),
        "can_quit": paths.FROZEN,
        "chat_model": llm.model_name(),
        "image_model": image_gen.image_model(),
    }


class TextBlock(BaseModel):
    label: Literal["Headline", "Subheading", "Body", "Call to action"]
    text: str = Field(max_length=120)


class ConceptRequest(BaseModel):
    post_idea: str = Field(min_length=1, max_length=500)
    caption: str | None = Field(default=None, max_length=4000)
    style: Literal["hq_zen", "local_bold", "dark_premium", "bright_studio", "campus_pitt", "campus_cmu"] = "hq_zen"
    format: Literal["portrait", "landscape", "square"] = "portrait"
    text_blocks: list[TextBlock] = Field(default_factory=list, max_length=5)
    offer_id: str | None = None
    offer_text: str | None = Field(default=None, max_length=200)
    offer_start: date | None = None
    offer_end: date | None = None
    logo: str | None = None
    logo_position: Literal["top_left", "top_right", "bottom_left", "bottom_right", "bottom_center"] = "top_right"
    message_id: int | None = None  # the chat answer this concept belongs to, so it reappears with that chat

    @field_validator("post_idea")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("post_idea must not be blank")
        return v.strip()


@app.post("/api/concept-image")
def concept_image(req: ConceptRequest, user: dict = Depends(current_user)) -> JSONResponse:
    try:
        history.check_message(user["id"], req.message_id)  # before any paid call
    except history.NotFound:
        raise HTTPException(status_code=404, detail=f"No chat answer with id {req.message_id}.") from None
    try:
        made = concept.make_concept(req.model_dump(exclude={"message_id"}))
    except concept.ConceptError as e:
        return JSONResponse(status_code=e.status, content=e.body)
    filename = made.pop("filename")
    return JSONResponse(history.save_image(user["id"], req.message_id, filename, made))


@app.get("/api/images/{image_id}")
def image_get(image_id: str, user: dict = Depends(current_user)) -> FileResponse:
    try:
        return FileResponse(history.image_file(user["id"], image_id), media_type="image/png")
    except history.NotFound:
        raise HTTPException(status_code=404, detail="No such image.") from None


class TextLayer(BaseModel):
    id: str = Field(max_length=40)
    kind: Literal["text"]
    label: str = Field(max_length=40)
    text: str = Field(min_length=1, max_length=200)
    x: float = Field(ge=0, le=1)  # top-left corner and box width, as shares of the image width / height
    y: float = Field(ge=0, le=1)
    w: float = Field(ge=0.02, le=1)
    size: float = Field(ge=0.005, le=0.3)  # font size as a share of the image width
    color: str = Field(max_length=7)
    bold: bool = False
    caps: bool = False
    font: str = Field(max_length=60)
    align: Literal["left", "center", "right"] = "center"
    locked: bool = False


class LogoLayer(BaseModel):
    id: str = Field(max_length=40)
    kind: Literal["logo"]
    name: str = Field(max_length=255)
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    w: float = Field(ge=0.02, le=1)


class LayersIn(BaseModel):
    layers: list[TextLayer | LogoLayer] = Field(max_length=12)


@app.put("/api/images/{image_id}/layers")
def image_layers(image_id: str, body: LayersIn, user: dict = Depends(current_user)) -> JSONResponse:
    try:
        details = history.image_details(user["id"], image_id)
        if "layers" not in details:
            raise HTTPException(status_code=400, detail="This image was made before the editor, so its words are part of "
                                                        "the picture and can't be edited.")
        layers = concept.validate_layers([l.model_dump() for l in body.layers], details)
        return JSONResponse(history.update_layers(user["id"], image_id, layers))
    except history.NotFound:
        raise HTTPException(status_code=404, detail="No such image.") from None
    except concept.ConceptError as e:
        return JSONResponse(status_code=e.status, content=e.body)


class FontOverride(BaseModel):
    allow_override: bool


@app.get("/api/fonts")
def fonts_get() -> dict:
    return concept.load_fonts()


@app.put("/api/fonts")
def fonts_put(body: FontOverride, _: dict = Depends(admin_user)) -> dict:
    return concept.set_font_override(body.allow_override)


class SuggestRequest(BaseModel):
    post_idea: str = Field(min_length=1, max_length=500)
    caption: str | None = Field(default=None, max_length=4000)
    offer_id: str | None = None
    offer_text: str | None = Field(default=None, max_length=200)
    offer_start: date | None = None
    offer_end: date | None = None


@app.post("/api/concept-text")
def concept_text(req: SuggestRequest) -> JSONResponse:
    try:
        return JSONResponse(concept.suggest_text(req.model_dump(mode="json")))
    except concept.ConceptError as e:
        return JSONResponse(status_code=e.status, content=e.body)


@app.get("/api/offers")
def offers_for_concepts() -> dict:
    """Offers that are active or upcoming today (the concept form's dropdown)."""
    from context import today
    from offers import get_offers

    found = get_offers(today())
    return {"today": today().isoformat(), "offers": found["active"] + found["upcoming"]}


# ---------- brand assets (local files in data/assets/) ----------

@app.get("/api/assets")
def assets_list() -> dict:
    return assets.list_assets()


@app.post("/api/assets/{kind}", status_code=201)
async def asset_upload(kind: str, file: UploadFile = File(...)) -> dict:
    try:
        return assets.save_asset(kind, file.filename or "asset", await file.read())
    except assets.AssetError as e:
        raise HTTPException(status_code=400, detail=str(e)) from None


@app.get("/api/assets/{kind}/{name}")
def asset_file(kind: str, name: str) -> FileResponse:
    try:
        return FileResponse(assets.asset_path(kind, name))
    except (KeyError, assets.AssetError):
        raise HTTPException(status_code=404, detail=f"No asset named '{name}'.") from None


@app.delete("/api/assets/{kind}/{name}")
def asset_delete(kind: str, name: str) -> dict:
    try:
        assets.delete_asset(kind, name)
    except (KeyError, assets.AssetError):
        raise HTTPException(status_code=404, detail=f"No asset named '{name}'.") from None
    return {"removed": name}


# ---------- calendars ----------

class CalendarEntry(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    start: date
    end: date
    type: Literal[calendars.TYPES]  # type: ignore[valid-type]
    school: Literal[calendars.SCHOOLS] = "both"  # type: ignore[valid-type]


class CalendarSave(BaseModel):
    entries: list[CalendarEntry] = Field(min_length=1)
    source: str = Field(default="Added by hand", max_length=120)


@app.post("/api/calendar/preview")
async def calendar_preview(file: UploadFile | None = File(default=None), text: str | None = Form(default=None)) -> dict:
    """Read a calendar without saving anything, so a person can review the entries first."""
    try:
        if file is not None:
            entries, warnings = calendars.read_upload(file.filename or "", await file.read())
        else:
            entries, warnings = calendars.read_text(text or "")
    except calendars.CalendarError as e:
        raise HTTPException(status_code=e.status, detail=str(e)) from None
    return {"entries": entries, "warnings": warnings}


@app.post("/api/calendar/entries", status_code=201)
def calendar_save(body: CalendarSave) -> dict:
    try:
        return calendars.save_entries([e.model_dump(mode="json") for e in body.entries], body.source)
    except calendars.CalendarError as e:
        raise HTTPException(status_code=e.status, detail=str(e)) from None


@app.get("/api/calendar/sources")
def calendar_sources() -> dict:
    return {"sources": calendars.list_sources()}


@app.delete("/api/calendar/sources")
def calendar_remove(source: str) -> dict:
    try:
        return {"removed_days": calendars.remove_source(source)}
    except KeyError:
        raise HTTPException(status_code=404, detail=f"No calendar named '{source}'.") from None


# ---------- editable guides ----------

class GuideEdit(BaseModel):
    text: str = Field(min_length=1, max_length=50000)


@app.get("/api/guides/{name}")
def guide_get(name: str) -> dict:
    if name not in GUIDE_PATHS:
        raise HTTPException(status_code=404, detail=f"No guide named '{name}'.")
    return {"name": name, "text": read_guide(name)}


@app.put("/api/guides/{name}")
def guide_put(name: str, body: GuideEdit) -> dict:
    if name not in GUIDE_PATHS:
        raise HTTPException(status_code=404, detail=f"No guide named '{name}'.")
    write_guide(name, body.text)
    return {"name": name, "text": body.text}


# ---------- AI settings ----------

KEY_PATTERN = r"^\S{20,300}$"
MODEL_PATTERN = r"^[\w.:-]{1,100}$"


class KeyCheck(BaseModel):
    api_key: str | None = Field(default=None, pattern=KEY_PATTERN)


class SettingsIn(KeyCheck):
    chat_model: str = Field(pattern=MODEL_PATTERN)
    image_model: str | None = Field(default=None, pattern=MODEL_PATTERN)
    image_quality: Literal["low", "medium", "high", "auto"] = "low"


@app.get("/api/settings")
def settings_get(_: dict = Depends(admin_user)) -> dict:
    return settings.current()


@app.post("/api/settings/models")
def settings_models(body: KeyCheck, _: dict = Depends(admin_user)) -> dict:
    try:
        return settings.models(body.api_key)
    except llm.LLMError as e:
        raise HTTPException(status_code=400, detail=str(e)) from None


@app.put("/api/settings")
def settings_put(body: SettingsIn, _: dict = Depends(admin_user)) -> dict:
    try:
        return settings.save(body.api_key, body.chat_model, body.image_model, body.image_quality)
    except llm.MissingAPIKey as e:
        raise HTTPException(status_code=400, detail=str(e)) from None


class DemoMode(BaseModel):
    on: bool


@app.put("/api/settings/demo")
def settings_demo(body: DemoMode, _: dict = Depends(admin_user)) -> dict:
    settings.set_demo(body.on)
    return {"mock_mode": agent.mock_mode()}


class QuitRequest(BaseModel):
    confirm: Literal[True]


@app.post("/api/quit")
def quit_app(_: QuitRequest) -> dict:
    """Packaged app only. On Mac there is no console window to close."""
    if not paths.FROZEN:
        raise HTTPException(status_code=404, detail="Only the packaged app can quit itself.")
    threading.Timer(0.5, os._exit, args=(0,)).start()  # lets this reply reach the browser first
    return {"quitting": True}


# Last, so every /api route above wins. This is what lets one process serve the whole app.
if paths.WEB_DIR.is_dir():
    app.mount("/", StaticFiles(directory=paths.WEB_DIR, html=True), name="web")
