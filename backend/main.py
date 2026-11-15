"""FastAPI app for the Wushiland static-content planner POC.

Run from this folder:  uvicorn main:app --reload
"""

from __future__ import annotations

import os
import threading
from datetime import date
from typing import Any, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

import paths  # noqa: E402

load_dotenv(paths.ENV_PATH)  # real environment variables win over .env

import agent  # noqa: E402
import assets  # noqa: E402
import calendars  # noqa: E402
import concept  # noqa: E402
import image_gen  # noqa: E402
import llm  # noqa: E402
import llm_config  # noqa: E402
import settings  # noqa: E402
from context import (  # noqa: E402
    GUIDE_PATHS, add_rule, list_rules, placeholder_data_active, read_guide, remove_rule, update_rule, write_guide,
)

app = FastAPI(title="Wushiland Static-Content Planner (POC)")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type"],
)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=50)

    @field_validator("messages")
    @classmethod
    def last_is_user(cls, v: list[ChatMessage]) -> list[ChatMessage]:
        if v[-1].role != "user":
            raise ValueError("the last message must have role 'user'")
        return v


class TraceItem(BaseModel):
    tool: str
    arguments: dict[str, Any]
    result: Any


class ChatResponse(BaseModel):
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


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    messages = [m.model_dump() for m in req.messages]
    try:
        answer, trace = agent.run(messages)
    except llm.MissingAPIKey as e:
        raise HTTPException(status_code=503, detail=str(e)) from None
    except llm.LLMError as e:
        raise HTTPException(status_code=502, detail=str(e)) from None
    return ChatResponse(answer=answer, trace=trace, placeholder_data_active=placeholder_data_active())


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
        "configured": agent.mock_mode() or bool(llm_config.api_key() and llm.model_name()),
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

    @field_validator("post_idea")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("post_idea must not be blank")
        return v.strip()


@app.post("/api/concept-image")
def concept_image(req: ConceptRequest) -> JSONResponse:
    try:
        return JSONResponse(concept.make_concept(req.model_dump()))
    except concept.ConceptError as e:
        return JSONResponse(status_code=e.status, content=e.body)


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
MODEL_PATTERN = r"^[\w./:-]{1,100}$"


class KeyCheck(BaseModel):
    api_key: str | None = Field(default=None, pattern=KEY_PATTERN)


class SettingsIn(KeyCheck):
    chat_model: str = Field(pattern=MODEL_PATTERN)
    image_model: str | None = Field(default=None, pattern=MODEL_PATTERN)
    image_quality: Literal["low", "medium", "high", "auto"] = "low"


@app.get("/api/settings")
def settings_get() -> dict:
    return settings.current()


@app.post("/api/settings/models")
def settings_models(body: KeyCheck) -> dict:
    try:
        return settings.models(body.api_key)
    except llm.LLMError as e:
        raise HTTPException(status_code=400, detail=str(e)) from None


@app.put("/api/settings")
def settings_put(body: SettingsIn) -> dict:
    try:
        return settings.save(body.api_key, body.chat_model, body.image_model, body.image_quality)
    except llm.MissingAPIKey as e:
        raise HTTPException(status_code=400, detail=str(e)) from None


class DemoMode(BaseModel):
    on: bool


@app.put("/api/settings/demo")
def settings_demo(body: DemoMode) -> dict:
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
