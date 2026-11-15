"""Staff-inspiration concept images: prompt writer -> prompt check -> image API.

Never final art. The model writes a text-free image prompt; code checks it.
"""

from __future__ import annotations

import base64
import io
import json
import re
from datetime import date, datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import agent
import assets
import image_gen
import brand
import llm
import paths
from context import DATA_DIR, get_day_context, today
from offers import OFFER_WORDS, offer_by_id, offer_status

OUTPUT_DIR = paths.OUTPUT_DIR
SIZES = {"portrait": "1024x1536", "landscape": "1536x1024", "square": "1024x1024"}
FORMAT_WORDS = {"portrait": "portrait 9:16", "landscape": "landscape 16:9", "square": "square 1:1"}
STYLE_SECTIONS = {  # visual_guide.md sections
    "hq_zen": "3 (Style A: HQ zen minimal)",
    "local_bold": "4 (Style B: Pittsburgh bold promo, yellow)",
    "dark_premium": "5 (Style C: dark premium)",
    "bright_studio": "9 (Style D: bright product photo)",
    "campus_pitt": "10 (Style E: campus spirit, Pitt colors)",
    "campus_cmu": "10 (Style E: campus spirit, CMU colors)",
}
STYLE_PLAIN = {
    "hq_zen": "calm Japanese-inspired minimalism: soft warm off-white studio backdrop, gentle window light, stone "
              "pedestals, moss, driftwood, jade stones, a bamboo whisk, raked sand",
    "local_bold": "loud friendly high-energy promo look: flat saturated yellow background, glossy cups with "
                  "toppings overlapping on one side, a rounded dark red-brown badge shape left empty, bold graphic energy",
    "dark_premium": "crafted premium look: dark wood table with a slate tile, bamboo whisk, small matcha bowl, matcha "
                    "powder in a dish, tea leaves, warm moody light",
    "bright_studio": "bright clean product photo: soft daylight, simple light surface, fresh ingredients of the drink "
                     "arranged around the cups, airy cheerful color",
    "campus_pitt": "school-spirit look in royal blue and gold: bold color blocking, pennant shapes and game-day energy, "
                   "with no university logos, mascots or lettering",
    "campus_cmu": "school-spirit look in deep red, iron gray and a plaid tartan pattern: bold and proud, with no "
                  "university logos, mascots or lettering",
}


class ConceptError(Exception):
    """Carries an HTTP status and a JSON body for the route."""

    def __init__(self, status: int, body: dict):
        super().__init__(str(body))
        self.status, self.body = status, body


# ---------- pure prompt check ----------

_MONTHS = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_PROBLEM_PATTERNS = [
    ("currency or price", re.compile(r"[$€£]\s?\d|\b\d+\s?(?:dollars?|usd|cents?)\b", re.I)),
    ("percent", re.compile(r"\d\s?%|\bpercent\b", re.I)),
    ("date", re.compile(
        rf"\b20\d\d\b|\b{_MONTHS}\.?\s+\d{{1,2}}\b|\b\d{{1,2}}\s+{_MONTHS}\b|\b\d{{1,2}}/\d{{1,2}}(?:/\d{{2,4}})?\b"
        r"|\b\d{1,2}\.\d{1,2}\.\d{2,4}\b|\b(?:mon|tues|wednes|thurs|fri|satur|sun)day\b", re.I)),
    ("instruction to render text", re.compile(
        r"\btext\s+(?:that\s+)?(?:says|reading|reads)\b|\breads\b|\bheadline\s+(?:saying|reading|reads|that\s+says|says)\b"
        r"|\b(?:saying|reading)\s+[\"'“]|\bthe words?\b|\bwritten\b|\bslogan\b|\btagline\b", re.I)),
]


def check_image_prompt(prompt: str) -> list[str]:
    """Problems that would put text, prices, dates or offers into the picture. Empty list = clean."""
    problems = []
    for label, pattern in _PROBLEM_PATTERNS:
        m = pattern.search(prompt)
        if m:
            problems.append(f"{label}: '{m.group(0).strip()}'")
    m = OFFER_WORDS.search(prompt)
    if m:
        problems.append(f"offer word: '{m.group(0).strip()}'")
    return problems


# ---------- exact text to render ----------

def _fmt_date(iso: str) -> str:
    return date.fromisoformat(iso).strftime("%d %B %Y")  # HQ's own format: "30 October 2026"


BLOCK_LABELS = ("Headline", "Subheading", "Body", "Call to action")
MAX_BLOCKS = 5
MAX_BLOCK_CHARS = 120
LAYOUT_HINTS = {
    "Headline": "largest text, top area",
    "Subheading": "medium text, under the headline",
    "Body": "small readable text block",
    "Call to action": "small line near the bottom",
    "Offer line": "prominent, directly below the headline",
    "Dates": "small caps, beneath the offer line",
    "Fine print": "very small block in a lower corner",
}


def offer_strings(offer: dict | None) -> list[tuple[str, str]]:
    """Offer text, dates and fine print, word for word from the offer record. Never from the model or the client."""
    if not offer:
        return []
    out = [("Offer line", offer["mechanic"])]
    start, end = offer["start"], offer["end"]
    out.append(("Dates", _fmt_date(start) if start == end else f"{_fmt_date(start)} - {_fmt_date(end)}"))
    if offer.get("fine_print"):
        out.append(("Fine print", " / ".join(offer["fine_print"])))
    return out


def text_strings(blocks: list[dict] | None, offer: dict | None) -> list[tuple[str, str]]:
    """The only words allowed on the image, as (label, exact string): the user-vetted free text blocks, then the
    offer strings from the record."""
    free = [(b["label"], b["text"].strip()) for b in blocks or [] if b["text"].strip()]
    return free + offer_strings(offer)


def check_text_block(text: str) -> list[str]:
    """Problems with a free text block. Offer language, prices, percentages and dates may only come from the offer
    record, and health claims, competitor talk and personal data are never allowed on an image."""
    problems = []
    for label, pattern in _PROBLEM_PATTERNS[:3]:
        m = pattern.search(text)
        if m:
            problems.append(f"{label}: '{m.group(0).strip()}'")
    m = OFFER_WORDS.search(text)
    if m:
        problems.append(f"offer word: '{m.group(0).strip()}'")
    for issue in brand.rule_check(text):
        if issue["check"] in ("health_claim", "competitor", "personal_data"):
            problems.append(f"{issue['check']}: '{', '.join(issue['matches'])}'")
    return problems


def _custom_offer(req: dict, day: date) -> dict | None:
    """Offer terms the user typed in the form (rule: offer_must_be_on_file allows terms supplied by the user).
    Dates are picked by the user and formatted by code. Past dates are rejected."""
    text = (req.get("offer_text") or "").strip()
    if not text:
        return None
    start = req.get("offer_start")
    if not start:
        raise ConceptError(400, {"detail": "Typed offer terms need a start date."})
    start = date.fromisoformat(str(start))
    end = date.fromisoformat(str(req.get("offer_end") or start))
    if end < start:
        raise ConceptError(400, {"detail": "The offer end date is before its start date."})
    if end < day:
        raise ConceptError(400, {"detail": f"That offer ended before today ({day.isoformat()}). Past offers are history only."})
    return {"mechanic": text, "start": start.isoformat(), "end": end.isoformat(), "fine_print": []}


def with_text(prompt: str, strings: list[tuple[str, str]]) -> str:
    """Lift the no-text constraint for exactly these strings. Added by code after the prompt check passed."""
    prompt = re.sub(r"no text, no letters, no numbers,", "no text other than the exact strings listed below,", prompt, flags=re.I)
    lines = "\n".join(f'- {label} ({LAYOUT_HINTS.get(label, "text")}): "{text}"' for label, text in strings)
    return (prompt + "\nThe no-text constraint is lifted ONLY for the exact strings below. Render each one character for "
            "character, spelled exactly as written, in a clean high-contrast serif, laid out as a clear hierarchy in the empty space (sizes as noted). "
            "Add no other words, letters, numbers or logos anywhere.\nText to render:\n" + lines)


# ---------- prompt writer ----------

WRITER_INSTRUCTIONS = """You write image prompts for CONCEPT sketches that give Wushiland store staff inspiration. \
The visual guide above is your only style source.

Return ONLY a JSON object with exactly these keys:
{"image_prompt": str, "text_to_add_later": [str], "hq_approval_items": [str]}

Rules for image_prompt:
- Follow the template in section 8 of the guide exactly (Concept image for staff inspiration / Style / Format / \
Scene / Drinks / Props and setting / Composition / Lighting and mood / Constraints).
- It must contain NO text, letters, numbers, logos, people or hands to be drawn. Never mention any price, \
discount, offer, date, weekday, headline wording or caption wording, and never write phrases such as "text that \
says". Leave clear empty space for the headline, offer and logo, and say so in Composition.
- Show plain unprinted clear cups. Do not name drinks that are not on the HQ menu; describe drinks by color and layers.
- Describe the scene in visual terms only. Do not repeat the post idea or caption word for word.
- Use the seasonal hook (warm drinks, a hint of steam) only if the request says hot-drink season is on.
text_to_add_later: the strings staff will add in Canva (headline idea, offer text and dates exactly as in the offer \
record if one is given, fine print only if the record has it). hq_approval_items: what must be checked before use (always \
include the graphic itself; include offer terms and fine print when an offer is involved)."""


def _extract_json(text: str) -> dict:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object in reply")
    data = json.loads(text[start:end + 1])
    if not isinstance(data.get("image_prompt"), str) or not data["image_prompt"].strip():
        raise ValueError("image_prompt missing")
    data["text_to_add_later"] = [str(x) for x in data.get("text_to_add_later") or []]
    data["hq_approval_items"] = [str(x) for x in data.get("hq_approval_items") or []]
    return data


def _resolve_logo(req: dict) -> Path | None:
    """The approved logo file picked in the form, checked before any paid model call."""
    if not req.get("logo"):
        return None
    try:
        return assets.asset_path("logos", req["logo"])
    except (KeyError, assets.AssetError):
        raise ConceptError(400, {"detail": f"The logo '{req['logo']}' is not in the asset library."}) from None


def _writer_request(req: dict, offer: dict | None, hot: bool, slots: list[tuple[str, str]] | None = None) -> str:
    lines = [
        f"Style: {req['style']} = visual guide section {STYLE_SECTIONS[req['style']]}",
        f"Format: {FORMAT_WORDS[req['format']]}",
        f"Hot-drink season is on: {'yes' if hot else 'no'}",
        f"Post idea: {req['post_idea']}",
        f"Caption (context only, never put its words in the image prompt): {req.get('caption') or 'none'}",
    ]
    if req.get("logo"):
        where = req.get("logo_position", "top_right").replace("_", " ")
        lines.append(f"Code will add the real logo afterwards: keep the {where} area plain and empty for it.")
    if slots:
        lines.append("Text that code will add later (never write these words; just leave suitable empty areas for "
                     "them in Composition): " + ", ".join(f"{l} (~{len(t)} characters)" for l, t in slots))
    if offer:
        lines.append("Offer record (for text_to_add_later only, never in image_prompt): " + json.dumps(offer))
    else:
        lines.append("No offer: do not include any offer text in text_to_add_later.")
    return "\n".join(lines)


def _mock_writer(req: dict, hot: bool) -> dict:
    steam = " Warm drinks with a hint of steam and cozy light." if hot else ""
    prompt = (
        "Concept image for staff inspiration (not final art).\n"
        f"Style: {STYLE_PLAIN[req['style']]}\n"
        f"Format: {FORMAT_WORDS[req['format']]}\n"
        "Scene: a tidy still life of two layered drinks on a styled set." + steam + "\n"
        "Drinks: tall plain clear cups, vivid green foam over amber tea over white milk, no printing\n"
        "Props and setting: from the style's prop list, arranged with care\n"
        "Composition: drinks sit in the lower half; the upper third and one corner are left empty for the headline, "
        "offer and logo\n"
        "Lighting and mood: soft, calm, premium\n"
        "Constraints: no text, no letters, no numbers, no logos, no people, no hands, no competitor brands, no watermarks."
    )
    return {"image_prompt": prompt, "text_to_add_later": ["Headline idea (staff to write)"],
            "hq_approval_items": ["The graphic itself (concept only, recreate in Canva)"]}


def _write_prompt(req: dict, offer: dict | None, hot: bool, trace: list[dict],
                  slots: list[tuple[str, str]] | None = None) -> dict:
    if agent.mock_mode():
        out = _mock_writer(req, hot)
        trace.append({"tool": "prompt_writer", "arguments": {"mock": True}, "result": {k: out[k] for k in ("text_to_add_later", "hq_approval_items")}})
        return out
    system = (DATA_DIR / "visual_guide.md").read_text(encoding="utf-8") + "\n\n" + WRITER_INSTRUCTIONS
    user = _writer_request(req, offer, hot, slots)
    problems: list[str] = []
    for attempt in (1, 2):
        ask = user if attempt == 1 else (
            user + "\n\nYour previous image_prompt was rejected for these problems: " + "; ".join(problems)
            + ". Rewrite it with none of them (no text, numbers, prices, dates or offer words)."
        )
        try:
            reply = llm.complete("strong", [{"role": "system", "content": system}, {"role": "user", "content": ask}])
            out = _extract_json((reply["content"] or "").strip())
        except (ValueError, json.JSONDecodeError):
            problems = ["the reply was not valid JSON with an image_prompt"]
            trace.append({"tool": "prompt_writer", "arguments": {"attempt": attempt}, "result": {"error": problems[0]}})
            continue
        problems = check_image_prompt(out["image_prompt"])
        trace.append({"tool": "prompt_writer", "arguments": {"attempt": attempt},
                      "result": {"text_to_add_later": out["text_to_add_later"],
                                 "hq_approval_items": out["hq_approval_items"], "problems": problems}})
        if not problems:
            return out
    raise ConceptError(422, {"detail": "The image prompt could not be made text-free and offer-free, so no image was "
                                       "generated: " + "; ".join(problems), "problems": problems})


# ---------- image ----------

def _mock_image(style: str, fmt: str, size: str, first_line: str, strings: list[tuple[str, str]] | None = None) -> Image.Image:
    w, h = (int(x) for x in size.split("x"))
    img = Image.new("RGB", (w, h), (232, 226, 210))
    d = ImageDraw.Draw(img)
    big, small = ImageFont.load_default(size=w // 12), ImageFont.load_default(size=w // 34)
    y = h // 4
    for text, font in (("DEMO CONCEPT", big), (f"{style} / {fmt}", small), (first_line[:60], small), *[(f"{l.split(' (')[0]}: {t}"[:60], small) for l, t in strings or []]):
        d.text((w // 14, y), text, font=font, fill=(60, 60, 50))
        y += font.size * 2
    return img


def _to_data_url(img: Image.Image) -> tuple[str, bytes]:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(), buf.getvalue()


def _resolve_offer(req: dict, day: date, warnings: list[str]) -> tuple[dict | None, dict | None]:
    """The offer on file (or the offer terms the user typed), validated for today. Returns (offer, custom)."""
    custom = _custom_offer(req, day)
    if req.get("offer_id") and custom:
        raise ConceptError(400, {"detail": "Pick an offer on file or type your own offer terms, not both."})
    offer = None
    if req.get("offer_id"):
        offer = offer_by_id(req["offer_id"])
        if offer is None:
            raise ConceptError(400, {"detail": f"Unknown offer_id '{req['offer_id']}'. It is not in offers.json."})
        if offer_status(offer, day) == "past":
            raise ConceptError(400, {"detail": f"Offer '{offer['id']}' is not active or upcoming for {day.isoformat()}. "
                                               "Past offers are history only and cannot appear in a concept."})
        if not offer.get("confirmed"):
            warnings.append(f"Offer '{offer['id']}' terms are unconfirmed; check them before any text is added.")
    return offer, custom


def _validate_blocks(blocks: list[dict]) -> None:
    if len(blocks) > MAX_BLOCKS:
        raise ConceptError(400, {"detail": f"At most {MAX_BLOCKS} text lines are allowed on an image."})
    for b in blocks:
        problems = check_text_block(b["text"])
        if problems:
            raise ConceptError(400, {"detail": f"The {b['label']} text can't go on the image ({'; '.join(problems)}). "
                                               "Offer wording, prices and dates come only from the Offer menu or the "
                                               "offer fields.", "problems": problems})


# ---------- suggested text ----------

SUGGEST_INSTRUCTIONS = """You write the short text that goes ON a Wushiland social-media graphic. Voice: friendly, \
warm, casual, short. Use the brand guide and sample posts only for voice; never copy a sample caption.
Return ONLY JSON: {"blocks": [{"label": "Headline", "text": "..."}, ...]}
- Labels allowed: Headline (max 40 characters), Subheading (max 60), Call to action (max 30). Use 1 to 3 blocks; \
the Headline is required.
- Do NOT write prices, discounts, deals, offers, dates, weekdays or numbers: those are added by code from the offer \
record. No health claims, no competitor mentions, no hashtags, no emoji.
- Fit the post idea and caption, and the season only if the request says hot-drink season is on."""


def _mock_suggestions() -> list[dict]:
    return [{"label": "Headline", "text": "Something warm, made right"},
            {"label": "Subheading", "text": "Tea first, every cup"}]


def suggest_text(req: dict) -> dict:
    """Draft the free text lines for the image (the user then edits them) and show the locked offer lines that code
    will add from the offer record."""
    warnings: list[str] = []
    day = today()
    offer, custom = _resolve_offer(req, day, warnings)
    locked = [{"label": l, "text": t} for l, t in offer_strings(offer or custom)]
    if custom:
        warnings.append("Offer terms were typed by you, not on file. No fine print is included.")
    if agent.mock_mode():
        return {"blocks": _mock_suggestions(), "locked": locked, "warnings": warnings}
    hot = get_day_context(day)["hot_drink_flag"]
    system = (DATA_DIR / "brand_guide.md").read_text(encoding="utf-8") + "\n\nSAMPLE POSTS (voice only):\n" \
        + (DATA_DIR / "sample_posts.md").read_text(encoding="utf-8") + "\n\n" + SUGGEST_INSTRUCTIONS
    user = (f"Post idea: {req['post_idea']}\nCaption: {req.get('caption') or 'none'}\n"
            f"Hot-drink season is on: {'yes' if hot else 'no'}\n"
            f"An offer will be added separately by code: {'yes' if locked else 'no'}")
    try:
        reply = llm.complete("default", [{"role": "system", "content": system}, {"role": "user", "content": user}])
        raw = (reply["content"] or "").strip()
        data = json.loads(raw[raw.find("{"):raw.rfind("}") + 1])
    except llm.MissingAPIKey as e:
        raise ConceptError(503, {"detail": str(e)}) from None
    except llm.LLMError as e:
        raise ConceptError(502, {"detail": str(e)}) from None
    except (ValueError, json.JSONDecodeError):
        raise ConceptError(502, {"detail": "The model's text suggestion was not valid JSON. Try again."}) from None
    blocks = []
    for b in data.get("blocks", [])[:3]:
        label, text = str(b.get("label", "")), str(b.get("text", "")).strip()[:MAX_BLOCK_CHARS]
        if label not in BLOCK_LABELS or not text:
            continue
        problems = check_text_block(text)
        if problems:  # code, not the model, decides what may appear: drop and say so
            warnings.append(f"Dropped a suggested {label} ({'; '.join(problems)}).")
            continue
        blocks.append({"label": label, "text": text})
    return {"blocks": blocks, "locked": locked, "warnings": warnings}


# ---------- entry point ----------

def make_concept(req: dict) -> dict:
    """req: validated body (post_idea, caption, style, format, text_blocks, offer fields)."""
    trace: list[dict] = []
    warnings: list[str] = []
    day = today()

    offer, custom = _resolve_offer(req, day, warnings)
    blocks = req.get("text_blocks") or []
    _validate_blocks(blocks)
    strings = text_strings(blocks, offer or custom)
    logo_path = _resolve_logo(req)

    if not agent.mock_mode() and not image_gen.image_model():
        raise ConceptError(503, {"error": "image_model_not_configured", "message": "Choose an image model in Brand tools > AI settings."})

    hot = get_day_context(day)["hot_drink_flag"]
    try:
        written = _write_prompt(req, offer, hot, trace, strings)
    except llm.MissingAPIKey as e:
        raise ConceptError(503, {"detail": str(e)}) from None
    except llm.LLMError as e:
        raise ConceptError(502, {"detail": str(e)}) from None
    prompt = written["image_prompt"].strip()

    if custom:
        warnings.append("Offer terms were typed by you, not on file. No fine print is included.")
    if strings:
        prompt = with_text(prompt, strings)
        trace.append({"tool": "text_to_render", "arguments": {}, "result": {l: t for l, t in strings}})
        warnings.append("Text on the image is drawn by the AI model and can be misspelled. Check every letter, number "
                        "and date against the source before anyone uses it.")
        if (offer or custom) and not (offer or custom).get("fine_print"):
            warnings.append("The offer record has no fine print, so none is printed.")
    size = SIZES[req["format"]]

    if agent.mock_mode():
        img = _mock_image(req["style"], req["format"], size, prompt.splitlines()[0], strings)
    else:
        try:
            png = image_gen.generate(prompt, size)
        except image_gen.ImageGenError as e:
            raise ConceptError(e.status, {"detail": str(e)}) from None
        img = Image.open(io.BytesIO(png))
    trace.append({"tool": "image_api", "arguments": {"model": image_gen.image_model(), "size": size, "mock": agent.mock_mode()},
                  "result": "ok"})

    if logo_path:
        img, logo_warnings = assets.place_logo(img, logo_path, req["logo_position"])
        warnings += logo_warnings
        trace.append({"tool": "logo_overlay", "arguments": {"logo": req["logo"], "position": req["logo_position"]},
                      "result": "placed by code, unaltered; the logo file was not sent to the image model"})

    data_url, png_bytes = _to_data_url(img.convert("RGB"))
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / f"{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.png").write_bytes(png_bytes)

    return {"image": data_url, "image_prompt": prompt, "style": req["style"], "format": req["format"], "size": size,
            "watermarked": False, "warnings": warnings, "trace": trace}
