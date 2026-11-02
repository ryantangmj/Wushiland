"""FastAPI app for the Wushiland static-content planner POC.

Run from this folder:  uvicorn main:app --reload
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

load_dotenv(Path(__file__).resolve().parent / ".env")  # real environment variables win over .env

import agent  # noqa: E402
import concept  # noqa: E402
import llm  # noqa: E402
from context import add_rule, list_rules, placeholder_data_active, remove_rule, update_rule  # noqa: E402

if not agent.mock_mode() and not llm.model_name():
    raise RuntimeError(
        "WUSHILAND_MODEL is not set. Set it to the OpenAI model name you want to use "
        "(export WUSHILAND_MODEL=<model-name>), or start with WUSHILAND_MOCK=1 for canned demo output."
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


@app.post("/api/rules", status_code=201)
def create_rule(rule: RuleIn) -> dict:
    try:
        return add_rule(rule.id, rule.description)
    except ValueError as e:
        raise HTTPException(status_code=409 if "already exists" in str(e) else 400, detail=str(e)) from None


class RuleEdit(BaseModel):
    description: str = Field(min_length=1, max_length=500)


@app.put("/api/rules/{rule_id}")
def edit_rule(rule_id: str, body: RuleEdit) -> dict:
    try:
        return update_rule(rule_id, body.description)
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
    }


class TextBlock(BaseModel):
    label: Literal["Headline", "Subheading", "Body", "Call to action"]
    text: str = Field(max_length=120)


class ConceptRequest(BaseModel):
    post_idea: str = Field(min_length=1, max_length=500)
    caption: str | None = Field(default=None, max_length=4000)
    style: Literal["hq_zen", "local_bold", "dark_premium"] = "hq_zen"
    format: Literal["portrait", "landscape", "square"] = "portrait"
    text_blocks: list[TextBlock] = Field(default_factory=list, max_length=5)
    offer_id: str | None = None
    offer_text: str | None = Field(default=None, max_length=200)
    offer_start: date | None = None
    offer_end: date | None = None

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
