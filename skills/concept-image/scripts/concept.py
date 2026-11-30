"""Staff-inspiration concept images: prompt writer -> prompt check -> image API.

Never final art. The model writes a text-free image prompt; code checks it. Words and logos are layers that code
places over the background and staff can move and restyle (validate_layers checks every edit).
"""

from __future__ import annotations

import io
import json
import re
import uuid
from datetime import date, datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import agent
import assets
import image_gen
import brand
import llm
import paths
import skills
from context import DATA_DIR, get_day_context, today
from offers import OFFER_WORDS, offer_by_id, offer_status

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
# Starting look of each kind of line: size is a share of the image width; "top" lines stack down from the top and
# "bottom" lines stack up from the bottom. Staff move and restyle them afterwards in the editor.
LAYER_STYLE = {
    "Headline": {"size": 0.075, "bold": True, "caps": True, "group": "top"},
    "Subheading": {"size": 0.042, "bold": False, "caps": False, "group": "top"},
    "Body": {"size": 0.03, "bold": False, "caps": False, "group": "top"},
    "Offer line": {"size": 0.045, "bold": True, "caps": False, "group": "top"},
    "Dates": {"size": 0.028, "bold": False, "caps": True, "group": "top"},
    "Call to action": {"size": 0.034, "bold": True, "caps": False, "group": "bottom"},
    "Fine print": {"size": 0.018, "bold": False, "caps": False, "group": "bottom"},
}
TEXT_COLOR = {"dark_premium": "#F5EFE0"}  # light text on the dark style; dark text everywhere else
DEFAULT_TEXT_COLOR = "#1F1F1F"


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


# ---------- prompt writer ----------

SKILL = skills.load("concept-image")
WRITER_INSTRUCTIONS = SKILL.instructions  # follows the template in data/visual_guide.md section 8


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
            out = _extract_json(llm.complete(system, ask))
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

MOCK_COLORS = {"hq_zen": (232, 226, 210), "local_bold": (247, 205, 40), "dark_premium": (48, 40, 34),
               "bright_studio": (244, 240, 232), "campus_pitt": (40, 70, 150), "campus_cmu": (150, 30, 40)}


def _mock_image(style: str, fmt: str, size: str) -> Image.Image:
    """A plain demo background in the style's main color. The text and logo layers go on top, as in real use."""
    w, h = (int(x) for x in size.split("x"))
    color = MOCK_COLORS.get(style, (232, 226, 210))
    img = Image.new("RGB", (w, h), color)
    d = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=w // 40)
    ink = (255, 255, 255) if sum(color) < 380 else (60, 60, 50)
    d.text((w // 14, h // 2), f"DEMO BACKGROUND  {style} / {fmt}", font=font, fill=ink)
    return img


def _save_png(img: Image.Image) -> str:
    """Save to outputs/concepts/ and return the file name. A random suffix keeps names unique across users."""
    paths.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:12]}.png"
    img.save(paths.OUTPUT_DIR / name, format="PNG")
    return name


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


# ---------- editable layers (text and logo, drawn over the background by the browser) ----------

FONTS_PATH = DATA_DIR / "fonts.json"
MAX_LOGOS = 2
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


DEFAULT_FONTS = {"default": "Georgia", "allowed": ["Georgia", "Times New Roman", "Palatino"],
                 "override": ["Helvetica", "Arial", "Trebuchet MS", "Verdana", "Courier New"], "allow_override": False}


def load_fonts() -> dict:
    """The brand fonts staff may pick, plus the wider list HQ can allow (allow_override). An install whose data
    folder predates fonts.json (the Mac app copies data/ only on first run) gets the defaults."""
    if not FONTS_PATH.is_file():
        return dict(DEFAULT_FONTS)
    return json.loads(FONTS_PATH.read_text(encoding="utf-8"))


def set_font_override(on: bool) -> dict:
    fonts = {**load_fonts(), "allow_override": bool(on)}
    FONTS_PATH.write_text(json.dumps(fonts, indent=2) + "\n", encoding="utf-8")
    return fonts


def _block_height(size: float, text: str, width: float, aspect: float, wide: bool) -> float:
    """Share of the image height a wrapped text block takes, erring on the tall side so blocks don't overlap
    (the browser does the real wrapping). Capitals and bold letters are wider."""
    per_line = max(1, int(width / (size * (0.75 if wide else 0.6))))
    lines, line = 1, 0
    for word in text.split():
        if line and line + 1 + len(word) > per_line:
            lines, line = lines + 1, len(word)
        else:
            line += (1 if line else 0) + len(word)
    return lines * size * 1.2 * aspect


def default_layers(strings: list[tuple[str, str]], style: str, size: str, top: float = 0.06,
                   bottom: float = 0.96) -> list[dict]:
    """Starting text layers: the exact strings, stacked down from the top or up from the bottom. Offer lines come
    from the offer record, so they are locked: staff can restyle and move them but not reword or remove them."""
    w_px, h_px = (int(x) for x in size.split("x"))
    aspect = w_px / h_px  # converts a share of the width into a share of the height
    font, color = load_fonts()["default"], TEXT_COLOR.get(style, DEFAULT_TEXT_COLOR)
    offer_labels = {"Offer line", "Dates", "Fine print"}
    layers = []
    for i, (label, text) in enumerate(strings):
        look = LAYER_STYLE.get(label, LAYER_STYLE["Body"])
        small = label == "Fine print"
        x, w = (0.06, 0.6) if small else (0.08, 0.84)
        height = _block_height(look["size"], text, w, aspect, look["caps"] or look["bold"])
        if look["group"] == "top":
            y, top = top, top + height + 0.015
        else:
            bottom -= height
            y, bottom = bottom, bottom - 0.015
        layers.append({"id": f"t{i}", "kind": "text", "label": label, "text": text, "x": x, "y": y, "w": w,
                       "size": look["size"], "color": color, "bold": look["bold"], "caps": look["caps"],
                       "font": font, "align": "left" if small else "center", "locked": label in offer_labels})
    return layers


def validate_layers(layers: list[dict], details: dict) -> list[dict]:
    """Check edited layers before they are saved. Raises ConceptError(400) with a message for the user.
    Free text gets the same checks as when the image was made; offer lines must be exactly the original ones."""
    fonts = load_fonts()
    allowed = set(fonts["allowed"]) | (set(fonts["override"]) if fonts.get("allow_override") else set())
    original_locked = sorted((l["label"], l["text"]) for l in details.get("layers", []) if l.get("locked"))
    locked, free, logos = [], [], []
    for layer in layers:
        if layer["kind"] == "logo":
            try:
                assets.asset_path("logos", layer["name"])
            except (KeyError, assets.AssetError):
                raise ConceptError(400, {"detail": f"The logo '{layer['name']}' is not in the asset library."}) from None
            logos.append(layer)
            continue
        if layer["font"] not in allowed:
            raise ConceptError(400, {"detail": f"The font '{layer['font']}' is not an allowed brand font."})
        if not _HEX.match(layer["color"]):
            raise ConceptError(400, {"detail": f"'{layer['color']}' is not a color like #1F1F1F."})
        if layer.get("locked"):
            locked.append((layer["label"], layer["text"]))
            continue
        if layer["label"] not in BLOCK_LABELS:
            raise ConceptError(400, {"detail": f"'{layer['label']}' is not a kind of line staff can add."})
        problems = check_text_block(layer["text"])
        if problems:
            raise ConceptError(400, {"detail": f"The {layer['label']} text can't go on the image ({'; '.join(problems)}). "
                                               "Offer wording, prices and dates come only from the offer.",
                                     "problems": problems})
        free.append(layer)
    if sorted(locked) != original_locked:
        raise ConceptError(400, {"detail": "The offer lines (🔒) come from the offer and can't be reworded or removed."})
    if len(free) > MAX_BLOCKS:
        raise ConceptError(400, {"detail": f"At most {MAX_BLOCKS} text lines are allowed on an image."})
    if len(logos) > MAX_LOGOS:
        raise ConceptError(400, {"detail": f"At most {MAX_LOGOS} logos are allowed on an image."})
    return layers


# ---------- suggested text ----------

SUGGEST_INSTRUCTIONS = SKILL.reference("suggest-text.md")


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
        raw = llm.complete(system, user)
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
    if (offer or custom) and not (offer or custom).get("fine_print"):
        warnings.append("The offer record has no fine print, so none is printed.")
    size = SIZES[req["format"]]

    if agent.mock_mode():
        img = _mock_image(req["style"], req["format"], size)
    else:
        try:
            png = image_gen.generate(prompt, size)
        except image_gen.ImageGenError as e:
            raise ConceptError(e.status, {"detail": str(e)}) from None
        img = Image.open(io.BytesIO(png))
    trace.append({"tool": "image_api", "arguments": {"model": image_gen.image_model(), "size": size, "mock": agent.mock_mode()},
                  "result": "ok"})

    # Words and logo are layers drawn by code over the text-free background, so they are spelled exactly and can
    # be moved and restyled in the editor. The image model never sees them.
    logo = None
    if logo_path:
        logo, logo_warnings = assets.logo_layer(img, logo_path, req["logo_position"])
        warnings += logo_warnings
    # Text starts clear of a logo in the same band, so nothing overlaps before anyone edits it.
    top = 0.06
    if logo and req["logo_position"].startswith("top"):
        with Image.open(logo_path) as f:
            top = logo["y"] + logo["w"] * (f.height / f.width) * img.width / img.height + 0.02
    bottom = logo["y"] - 0.02 if logo and req["logo_position"].startswith("bottom") else 0.96
    layers = default_layers(strings, req["style"], f"{img.width}x{img.height}", top, bottom)
    if strings:
        trace.append({"tool": "text_layers", "arguments": {}, "result": {l: t for l, t in strings}})
    if logo:
        layers.append(logo)
        trace.append({"tool": "logo_overlay", "arguments": {"logo": req["logo"], "position": req["logo_position"]},
                      "result": "placed by code as a layer, unaltered; the logo file was not sent to the image model"})

    filename = _save_png(img.convert("RGB"))
    return {"filename": filename, "image_prompt": prompt, "style": req["style"], "format": req["format"], "size": size,
            "watermarked": False, "warnings": warnings, "trace": trace, "layers": layers}
