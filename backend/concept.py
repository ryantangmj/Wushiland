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
import image_gen
import llm
from context import DATA_DIR, get_day_context, today
from offers import OFFER_WORDS, offer_by_id, offer_status

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "outputs" / "concepts"
SIZES = {"portrait": "1024x1536", "landscape": "1536x1024", "square": "1024x1024"}
FORMAT_WORDS = {"portrait": "portrait 9:16", "landscape": "landscape 16:9", "square": "square 1:1"}
STYLE_SECTIONS = {  # visual_guide.md sections
    "hq_zen": "3 (Style A: HQ zen minimal)",
    "local_bold": "4 (Style B: Pittsburgh bold promo, yellow)",
    "dark_premium": "5 (Style C: dark premium)",
}
STYLE_PLAIN = {
    "hq_zen": "calm Japanese-inspired minimalism: soft warm off-white studio backdrop, gentle window light, stone "
              "pedestals, moss, driftwood, jade stones, a bamboo whisk, raked sand",
    "local_bold": "loud friendly high-energy promo look: flat saturated yellow background, glossy cups with "
                  "toppings overlapping on one side, a rounded dark red-brown badge shape left empty, bold graphic energy",
    "dark_premium": "crafted premium look: dark wood table with a slate tile, bamboo whisk, small matcha bowl, matcha "
                    "powder in a dish, tea leaves, warm moody light",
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


def text_strings(headline: str | None, offer: dict | None) -> list[tuple[str, str]]:
    """The only words allowed on the image, as (label, exact string). The headline is what the user typed.
    Offer text, dates and fine print come word for word from the offer record, never from the model."""
    out: list[tuple[str, str]] = []
    if headline and headline.strip():
        out.append(("Headline", headline.strip()))
    if offer:
        out.append(("Offer line", offer["mechanic"]))
        start, end = offer["start"], offer["end"]
        out.append(("Dates", _fmt_date(start) if start == end else f"{_fmt_date(start)} - {_fmt_date(end)}"))
        if offer.get("fine_print"):
            out.append(("Fine print (very small block in a lower corner)", " / ".join(offer["fine_print"])))
    return out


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
    lines = "\n".join(f'- {label}: "{text}"' for label, text in strings)
    return (prompt + "\nThe no-text constraint is lifted ONLY for the exact strings below. Render each one character for "
            "character, spelled exactly as written, in a clean high-contrast serif, placed in the empty space. "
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
record if one is given, fine print only if the record has it). hq_approval_items: what HQ must approve (always \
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


def _writer_request(req: dict, offer: dict | None, hot: bool) -> str:
    lines = [
        f"Style: {req['style']} = visual guide section {STYLE_SECTIONS[req['style']]}",
        f"Format: {FORMAT_WORDS[req['format']]}",
        f"Hot-drink season is on: {'yes' if hot else 'no'}",
        f"Post idea: {req['post_idea']}",
        f"Caption (context only, never put its words in the image prompt): {req.get('caption') or 'none'}",
    ]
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
            "hq_approval_items": ["The graphic itself (concept only, recreate in Canva or with HQ)"]}


def _write_prompt(req: dict, offer: dict | None, hot: bool, trace: list[dict]) -> dict:
    if agent.mock_mode():
        out = _mock_writer(req, hot)
        trace.append({"tool": "prompt_writer", "arguments": {"mock": True}, "result": {k: out[k] for k in ("text_to_add_later", "hq_approval_items")}})
        return out
    system = (DATA_DIR / "visual_guide.md").read_text(encoding="utf-8") + "\n\n" + WRITER_INSTRUCTIONS
    user = _writer_request(req, offer, hot)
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

def _mock_image(style: str, fmt: str, size: str, first_line: str, strings: list[tuple[str, str]] | None = None) -> Image.Image:
    w, h = (int(x) for x in size.split("x"))
    img = Image.new("RGB", (w, h), (232, 226, 210))
    d = ImageDraw.Draw(img)
    big, small = ImageFont.load_default(size=w // 12), ImageFont.load_default(size=w // 34)
    y = h // 4
    for text, font in ((f"MOCK CONCEPT", big), (f"{style} / {fmt}", small), (first_line[:60], small), *[(f"{l.split(' (')[0]}: {t}"[:60], small) for l, t in strings or []]):
        d.text((w // 14, y), text, font=font, fill=(60, 60, 50))
        y += font.size * 2
    return img


def _to_data_url(img: Image.Image) -> tuple[str, bytes]:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(), buf.getvalue()


# ---------- entry point ----------

def make_concept(req: dict) -> dict:
    """req: validated body (post_idea, caption, style, format, offer_id)."""
    trace: list[dict] = []
    warnings: list[str] = []
    day = today()

    offer = None
    custom = _custom_offer(req, day)
    if req.get("offer_id") and custom:
        raise ConceptError(400, {"detail": "Pick an offer on file or type your own offer terms, not both."})
    if req.get("headline") and not req.get("offer_id") and not custom and OFFER_WORDS.search(req["headline"]):
        raise ConceptError(400, {"detail": "The headline contains offer language. Pick the offer in the Offer menu "
                                           "so its terms come from offers.json."})
    if req.get("offer_id"):
        offer = offer_by_id(req["offer_id"])
        if offer is None:
            raise ConceptError(400, {"detail": f"Unknown offer_id '{req['offer_id']}'. It is not in offers.json."})
        if offer_status(offer, day) == "past":
            raise ConceptError(400, {"detail": f"Offer '{offer['id']}' is not active or upcoming for {day.isoformat()}. "
                                               "Past offers are history only and cannot appear in a concept."})
        if not offer.get("confirmed"):
            warnings.append(f"Offer '{offer['id']}' terms are unconfirmed; HQ must confirm them before any text is added.")

    if not agent.mock_mode() and not image_gen.image_model():
        raise ConceptError(503, {"error": "image_model_not_configured", "message": "Set WUSHILAND_IMAGE_MODEL"})

    hot = get_day_context(day)["hot_drink_flag"]
    try:
        written = _write_prompt(req, offer, hot, trace)
    except llm.MissingAPIKey as e:
        raise ConceptError(503, {"detail": str(e)}) from None
    except llm.LLMError as e:
        raise ConceptError(502, {"detail": str(e)}) from None
    prompt = written["image_prompt"].strip()

    strings = text_strings(req.get("headline"), offer or custom)
    if custom:
        warnings.append("Offer terms were typed by you, not on file. HQ must confirm them, and supply the fine print, before posting.")
    if strings:
        prompt = with_text(prompt, strings)
        trace.append({"tool": "text_to_render", "arguments": {}, "result": {l: t for l, t in strings}})
        warnings.append("Text on the image is drawn by the AI model and can be misspelled. Check every letter, number "
                        "and date against the source before anyone uses it.")
        if (offer or custom) and not (offer or custom).get("fine_print"):
            warnings.append("The offer record has no fine print; HQ must supply it before posting.")
    size = SIZES[req["format"]]

    if agent.mock_mode():
        img = _mock_image(req["style"], req["format"], size, prompt.splitlines()[0], strings)
    else:
        try:
            png = image_gen.generate(prompt, size)
        except image_gen.ImageGenError as e:
            raise ConceptError(e.status, {"detail": str(e)}) from None
        img = Image.open(io.BytesIO(png))
    trace.append({"tool": "image_api", "arguments": {"size": size, "mock": agent.mock_mode()},
                  "result": "ok"})

    data_url, png_bytes = _to_data_url(img.convert("RGB"))
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / f"{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.png").write_bytes(png_bytes)

    return {"image": data_url, "image_prompt": prompt, "style": req["style"], "format": req["format"], "size": size,
            "watermarked": False, "warnings": warnings, "trace": trace}
