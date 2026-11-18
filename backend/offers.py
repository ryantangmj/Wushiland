"""Offers on file. Pure Python: code decides what is active, upcoming or past."""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from functools import lru_cache

import paths

OFFERS_PATH = paths.DATA_DIR / "offers.json"
RECENT_DAYS = 365

# Offer language, shared by the draft-copy guard and the image-prompt check.
OFFER_WORDS = re.compile(
    r"\bbogo\b|buy one,? get one|\bb2g1\b|buy (?:2|two),? get (?:1|one)|\d*\s?%\s?off|percent off|\$\s?\d"
    r"|(?<!feel )\bfree\b|discount|coupon|voucher|\bdeals?\b|2 for 1|two for one",
    re.I,
)


@lru_cache
def load_offers() -> dict:
    with open(OFFERS_PATH, encoding="utf-8") as f:
        return json.load(f)


def offer_by_id(offer_id: str) -> dict | None:
    return next((o for o in load_offers()["offers"] if o["id"] == offer_id), None)


def offer_status(offer: dict, d: date) -> str:
    """'active' (start <= d <= end), 'upcoming' (starts after d) or 'past'."""
    start, end = date.fromisoformat(offer["start"]), date.fromisoformat(offer["end"])
    if start <= d <= end:
        return "active"
    return "upcoming" if start > d else "past"


def get_offers(d: date | str) -> dict:
    """Agent tool: the offers on file in data/offers.json, sorted by status for date d.

    The model must call this before writing any promotion copy, and may only promote an offer that is active or
    upcoming here (or whose terms the user typed). The offer guard in agent.py enforces that.

    Args:
        d: the date the post is for (date or YYYY-MM-DD).

    Returns:
        {"active": [...], "upcoming": [...], "recent_past": [...]}. Each offer record keeps its id, mechanic,
        items, start, end, fine_print and confirmed flag. recent_past means ended within the last 365 days:
        history only, never a current offer.
    """
    if isinstance(d, str):
        d = date.fromisoformat(d)
    out: dict[str, list] = {"active": [], "upcoming": [], "recent_past": []}
    for o in load_offers()["offers"]:
        status = offer_status(o, d)
        if status == "active":
            out["active"].append(o)
        elif status == "upcoming":
            out["upcoming"].append(o)
        elif d - date.fromisoformat(o["end"]) <= timedelta(days=RECENT_DAYS):
            out["recent_past"].append(o)
    return out
