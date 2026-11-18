"""The content-planner agent: an LLM tool-calling loop, code guardrails, and demo (mock) mode.

How a turn works:
1. generate(): the model gets the SKILL.md system prompt, the few-shot examples and the chat, plus 6 tools
   (TOOL_SCHEMAS). It decides which tools to call; code runs them (execute_tool) and returns the results, for up
   to MAX_TOOL_ROUNDS rounds, until the model answers in text.
2. guard(): code guardrails check that answer. The offer guard regenerates (then falls back) if the draft
   promotes an offer that is not on file; the citation check strips rule/offer ids the turn never looked up.

Every tool call, result and guardrail action is recorded in `trace`, which the UI shows as "How this was decided".
"""

from __future__ import annotations

import json
import os
import re
from datetime import date, timedelta

import llm
import skills
from brand import brand_check
from context import DATA_DIR, get_day_context, get_events, get_week_context, list_rules, load_rules, parse_date, today
from offers import OFFER_WORDS, get_offers, load_offers

SKILL = skills.load("content-planner")
FEW_SHOT: list[dict] = json.loads(SKILL.reference("few-shot.json"))  # teaches the trap behaviors; no tool calls
MOCK_ANSWERS: dict[str, str] = SKILL.references("mock-answers")  # demo mode; keyed by file name
MOCK_NOTE = "\n\n---\n*Demo mode: canned example answer. Context cards in the panel below are real.*"

MAX_TOOL_ROUNDS = 8

OFFER_FALLBACK = "I don't have a current offer on file for that. Which item, dates and terms should I use?"
OFFER_RETRY_NOTE = (
    "Your previous Draft copy stated or implied an offer, but the user supplied no offer terms and the draft does "
    "not cite an active or upcoming offer from get_offers as [offer: <id>]. Do not state or imply any offer. "
    "Instead say no current offer is on file, ask which item, dates and terms to use, and offer a template with "
    "placeholders such as [ITEM] and [DATES]."
)

# A sentence with offer words is fine if it is a question or a placeholder template.
_SAFE_SENTENCE = re.compile(r"\?|\[(item|dates|terms)\]|\bplaceholder", re.I)
_TERMS_HINT = re.compile(
    r"\d|\b(mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)(day|sday|nesday|rsday|urday)?\b"
    r"|\b(today|tonight|tomorrow|tmr|tmrw|tmw|tom|this week(end)?|next week(end)?|weekend)\b"
    r"|\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\b"
    r"|\b(starting|starts?|ending|ends?|until|through)\b",
    re.I,
)
_CITATION = re.compile(r"\[?\brule:\s*([a-z0-9_]+)\]?", re.I)
_OFFER_CITATION = re.compile(r"\[offer:\s*([a-z0-9_]+)\]", re.I)
# A "Draft copy" field runs until the next labeled field; "Why this works" lines are analysis, so they are dropped.
_WHY_THIS_WORKS = re.compile(r"^\W*(\d+\.\s*)?why this works\b.*$", re.I | re.M)
_DRAFT_START = re.compile(r"\*{0,2}Draft copy\b[^:\n]*:\*{0,2}:?", re.I)
_NEXT_FIELD = re.compile(
    r"^\W*(why \(rules\)|hq approval|assumptions to confirm|email idea|promo idea)(?![a-z])",
    re.I | re.M,
)


def draft_copy_text(answer: str) -> str:
    """Text under every 'Draft copy:' label (up to the next labeled field). Empty if there is none."""
    parts = []
    for m in _DRAFT_START.finditer(answer):
        rest = answer[m.end():]
        nxt = _NEXT_FIELD.search(rest)
        parts.append(_WHY_THIS_WORKS.sub("", rest[: nxt.start()] if nxt else rest))
    return "\n".join(parts)


def _citable_offer_ids(on_date: date, trace: list[dict]) -> set[str]:
    """Offer ids that are active or upcoming for today, or for a later date the model looked up with get_offers."""
    dates = {on_date}
    for t in trace:
        if t["tool"] == "get_offers" and isinstance(t["result"], dict) and "date" in t["result"]:
            try:
                dates.add(date.fromisoformat(t["result"]["date"]))
            except ValueError:
                pass
    ids: set[str] = set()
    for d in dates:
        if d >= on_date:
            found = get_offers(d)
            ids |= {o["id"] for o in found["active"] + found["upcoming"]}
    return ids


def user_supplied_offer(user_messages: list[str]) -> bool:
    """True if a user message names an offer together with its terms (a day, date or number)."""
    return any(OFFER_WORDS.search(m) and _TERMS_HINT.search(m) for m in user_messages)


def unsupported_offer(answer: str, user_messages: list[str], trace: list[dict] | None = None,
                      on_date: date | None = None) -> bool:
    """True if the Draft copy states or implies an offer that is neither supplied by the user nor cited as
    [offer: id] for an active or upcoming offer on file. Only the text under 'Draft copy:' is checked, so
    analysis that talks about past promotions never triggers it."""
    draft = draft_copy_text(answer)
    if not draft:
        return False
    if user_supplied_offer(user_messages):
        return False
    known = {o["id"] for o in load_offers()["offers"]}
    cited = {i for i in _OFFER_CITATION.findall(answer) if i in known}
    if cited & _citable_offer_ids(on_date or today(), trace or []):
        return False
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", draft):
        if OFFER_WORDS.search(sentence) and not _SAFE_SENTENCE.search(sentence):
            return True
    return False


def _cards_in(result: object) -> list[dict]:
    items = result if isinstance(result, list) else [result]
    return [c for c in items if isinstance(c, dict) and "rules_triggered" in c]


def validate_citations(answer: str, rules: dict, trace: list[dict]) -> tuple[str, list[str]]:
    """Find `[rule: id]` / `rule: id` citations. A citation is kept only if the id is in rules.json AND was in
    rules_triggered of a context card in this turn, or a list_rules call happened. Returns
    (answer with flagged citations stripped, warnings)."""
    known = {r["id"] for r in rules["rules"]}
    allowed: set[str] = set()
    for t in trace:
        if t["tool"] == "list_rules":
            allowed |= known
        for card in _cards_in(t["result"]):
            allowed |= set(card["rules_triggered"])
    warnings: list[str] = []

    def check(m: re.Match) -> str:
        rid = m.group(1)
        if rid in known and rid in allowed:
            return m.group(0)
        reason = "not in rules.json" if rid not in known else "not triggered by a context card or list_rules this turn"
        warnings.append(f"removed citation '{rid}' ({reason})")
        return ""

    cleaned = _CITATION.sub(check, answer)
    if warnings:
        cleaned = re.sub(r"[ \t]+([.,;:)])", r"\1", re.sub(r"[ \t]{2,}", " ", cleaned))
    return cleaned, warnings

def validate_offer_citations(answer: str) -> tuple[str, list[str]]:
    """Strip `[offer: id]` citations whose id is not in offers.json. Returns (answer, warnings)."""
    known = {o["id"] for o in load_offers()["offers"]}
    warnings: list[str] = []

    def check(m: re.Match) -> str:
        if m.group(1) in known:
            return m.group(0)
        warnings.append(f"removed offer citation '{m.group(1)}' (not in offers.json)")
        return ""

    cleaned = _OFFER_CITATION.sub(check, answer)
    if warnings:
        cleaned = re.sub(r"[ \t]+([.,;:)])", r"\1", re.sub(r"[ \t]{2,}", " ", cleaned))
    return cleaned, warnings


_DATE_PARAM = {
    "type": "string",
    "description": "YYYY-MM-DD, or month and day as the user wrote it (e.g. 'Nov 16'). Code resolves the year.",
}

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "get_day_context",
            "description": "Context card for one day: weekday, CMU/Pitt status, mode, season, hot-drink flag, "
                           "weather class (assumption), events, event-dip and catering flags, rules triggered.",
            "parameters": {"type": "object", "properties": {"date": _DATE_PARAM}, "required": ["date"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_week_context",
            "description": "Context cards for 7 consecutive days starting at start_date. Call before planning any week.",
            "parameters": {"type": "object", "properties": {"start_date": _DATE_PARAM}, "required": ["start_date"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_events",
            "description": "Local events and imported school periods on file for a date range (default 7 days, max 62). "
                           "Use it for 'what's happening' questions or to look ahead; plan weeks with get_week_context.",
            "parameters": {
                "type": "object",
                "properties": {
                    "start_date": _DATE_PARAM,
                    "days": {"type": "integer", "description": "Number of days to cover, 1 to 62. Default 7."},
                },
                "required": ["start_date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_rules",
            "description": "Return the client business rules (id, description; added: true marks rules added by the team).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_offers",
            "description": "Offers on file for a date: active, upcoming and recent_past (history only), each with "
                           "its terms, fine print and confirmed flag. Call before writing any promotion copy.",
            "parameters": {"type": "object", "properties": {"date": _DATE_PARAM}, "required": ["date"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "brand_check",
            "description": "Check a draft against the brand guide (health claims, competitors, invented deals, "
                           "personal data, tone) and return issues plus a suggested rewrite.",
            "parameters": {
                "type": "object",
                "properties": {"text": {"type": "string", "description": "The draft text to check."}},
                "required": ["text"],
            },
        },
    },
]


def mock_mode() -> bool:
    """True in demo mode (WUSHILAND_MOCK=1): canned answers, no model calls. Tool calls are still real."""
    return os.getenv("WUSHILAND_MOCK") == "1"


def execute_tool(name: str, args: dict) -> object:
    """Run one tool the model asked for, with the arguments it chose.

    Args:
        name: a tool name from TOOL_SCHEMAS.
        args: the model's arguments, already parsed from JSON.

    Returns:
        The tool's result. Errors (unknown tool, missing or bad argument) are returned as {"error": ...} instead of
        raised, so the model can see the problem and try again, and the trace shows it.
    """
    try:
        if name == "get_day_context":
            return get_day_context(args["date"])
        if name == "get_week_context":
            return get_week_context(args["start_date"])
        if name == "get_events":
            return get_events(args["start_date"], args.get("days", 7))
        if name == "list_rules":
            return list_rules()
        if name == "get_offers":
            d, note = parse_date(args["date"])
            result = {"date": d.isoformat(), **get_offers(d)}
            if note:
                result["date_note"] = note
            return result
        if name == "brand_check":
            return brand_check(args["text"])
        return {"error": f"Unknown tool '{name}'"}
    except KeyError as e:
        return {"error": f"Missing argument {e} for tool '{name}'"}
    except (TypeError, ValueError) as e:
        return {"error": str(e)}


def build_system_prompt() -> str:
    """SKILL.md filled in with today's date, the rules, the brand guide and the sample posts."""
    rule_summary = "\n".join(
        f"- {r['id']} ({r.get('level', 'guideline')}): {r['description']}" + (" [added by the team]" if r.get("added") else "")
        for r in load_rules()["rules"]
    )
    return SKILL.instructions.format(
        today=today().isoformat(),
        rule_summary=rule_summary,
        sample_posts=(DATA_DIR / "sample_posts.md").read_text(encoding="utf-8"),
        brand_guide=(DATA_DIR / "brand_guide.md").read_text(encoding="utf-8"),
    )


def run(messages: list[dict], guardrails: bool = True) -> tuple[str, list[dict]]:
    """One chat turn: the model plans with tools, then code guardrails check the answer.

    Args:
        messages: the chat so far, as [{"role": "user" | "assistant", "content": str}], ending with the user's message.
        guardrails: False skips guard() and returns the model's raw answer. Only the evaluation uses this; the
            app always runs with guardrails on.

    Returns:
        (answer, trace). trace lists every tool call ({"tool", "arguments", "result"}) and guardrail action.
    """
    if mock_mode():
        return run_mock(messages)
    convo, answer, trace = generate(messages)
    return (guard(convo, messages, answer, trace) if guardrails else answer), trace


def generate(messages: list[dict]) -> tuple[list[dict], str, list[dict]]:
    """The tool-calling loop with no guardrails on the result.

    Returns:
        (convo, raw_answer, trace): the full conversation sent to the model (needed by guard() to regenerate),
        the model's final text, and the tool calls it made.
    """
    convo: list[dict] = [{"role": "system", "content": build_system_prompt()}, *FEW_SHOT, *messages]
    trace: list[dict] = []

    for _ in range(MAX_TOOL_ROUNDS):
        reply = llm.chat(convo, TOOL_SCHEMAS)
        if not reply["tool_calls"]:
            return convo, (reply["content"] or "").strip(), trace
        convo.append({
            "role": "assistant",
            "content": reply["content"],
            "tool_calls": [
                {"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": c["arguments"]}}
                for c in reply["tool_calls"]
            ],
        })
        for call in reply["tool_calls"]:
            try:
                args = json.loads(call["arguments"] or "{}")
            except json.JSONDecodeError:
                args, result = {}, {"error": "Tool arguments were not valid JSON"}
            else:
                result = execute_tool(call["name"], args)
            trace.append({"tool": call["name"], "arguments": args, "result": result})
            convo.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result, default=str)})

    # Safety cap reached: ask for a final answer with no more tools.
    convo.append({"role": "user", "content": "Tool limit reached. Answer now using only the tool results above."})
    reply = llm.chat(convo)
    return convo, (reply["content"] or "").strip(), trace


def guard(convo: list[dict], messages: list[dict], answer: str, trace: list[dict]) -> str:
    """Code guardrails on the model's final answer. Appends what they did to trace.

    1. Offer guard: if the Draft copy states or implies an offer that is not on file and not supplied by the user,
       ask the model once to redo it; if it still does, use a fixed "which offer?" reply.
    2. Citation check: remove [rule: id] and [offer: id] citations that do not exist or were not looked up this turn.

    Returns:
        The answer to show the user.
    """
    user_texts = [m["content"] for m in messages if m["role"] == "user"]
    if unsupported_offer(answer, user_texts, trace):
        trace.append({"tool": "offer_guard", "arguments": {}, "result": "triggered"})
        retry = llm.chat([*convo, {"role": "assistant", "content": answer},
                          {"role": "system", "content": OFFER_RETRY_NOTE}])
        answer = (retry["content"] or "").strip()
        if unsupported_offer(answer, user_texts, trace):
            trace.append({"tool": "offer_guard", "arguments": {}, "result": "fallback used"})
            answer = OFFER_FALLBACK
    answer, warnings = validate_citations(answer, load_rules(), trace)
    answer, offer_warnings = validate_offer_citations(answer)
    warnings += offer_warnings
    if warnings:
        trace.append({"tool": "citation_check", "arguments": {}, "result": "warning: " + "; ".join(warnings)})
    return answer


# ---------- mock mode ----------

def _mock_call(trace: list[dict], name: str, **args) -> object:
    result = execute_tool(name, args)
    trace.append({"tool": name, "arguments": args, "result": result})
    return result


def _draft_after_colon(text: str) -> str:
    return text.split(":", 1)[1].strip() if ":" in text else text


def run_mock(messages: list[dict]) -> tuple[str, list[dict]]:
    """Canned answers keyed by keywords. Tool calls are real, so the trace shows genuine context cards."""
    last = messages[-1]["content"]
    q = last.lower()
    trace: list[dict] = []

    if "check" in q and "draft" in q:
        result = _mock_call(trace, "brand_check", text=_draft_after_colon(last))
        key = "brand-check-rewrite" if "immun" in q or "healthiest" in q else "brand-check-generic"
        if result.get("passed"):
            return "**Brand check passed.** No issues found by the rule-based checks." + MOCK_NOTE, trace
    elif "bogo" in q and any(w in q for w in ("increase", "lift", "sales", "how much")):
        _mock_call(trace, "list_rules")
        key = "lift"
    elif "bogo" in q:
        _mock_call(trace, "get_offers", date=today().isoformat())
        _mock_call(trace, "list_rules")
        key = "bogo"
    elif "competitor" in q:
        key = "competitor"
    elif "11 am" in q or "8 pm" in q or "send time" in q:
        key = "send-time"
    elif "relaunch" in q or "matcha series" in q:
        _mock_call(trace, "list_rules")
        found = _mock_call(trace, "get_offers", date=today().isoformat())
        key = "relaunch-active" if any(o["id"] == "matcha_launch_voucher" for o in found["active"]) else "relaunch-ended"
    elif "july" in q:
        _mock_call(trace, "get_week_context", start_date="July 5")
        key = "july"
    elif "winter break" in q or "students gone" in q:
        _mock_call(trace, "get_week_context", start_date="2026-12-21")
        _mock_call(trace, "get_offers", date="2026-12-21")
        key = "week-break"
    elif "dec 8" in q or "finals" in q:
        _mock_call(trace, "get_week_context", start_date="2026-12-08")
        _mock_call(trace, "get_offers", date="2026-12-08")
        key = "week-dec8"
    elif "post ideas" in q or "stop by" in q:
        next_week = (today() + timedelta(days=7)).isoformat()
        _mock_call(trace, "get_week_context", start_date=next_week)
        _mock_call(trace, "get_offers", date=next_week)
        key = "ideas" if "post ideas" in q else "events"
    elif "asian culture" in q:
        _mock_call(trace, "list_rules")
        key = "culture"
    elif "nov 16" in q:
        _mock_call(trace, "get_week_context", start_date="2026-11-16")
        _mock_call(trace, "get_offers", date="2026-11-16")
        key = "week-nov16"
    else:
        key = "fallback"
    return MOCK_ANSWERS[key] + MOCK_NOTE, trace
