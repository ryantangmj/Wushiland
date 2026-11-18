"""Day and week context cards.

Pure Python, no LLM. All date math, calendar lookups and rule triggering happen
here so the model only ever words facts that code has already decided.
"""

from __future__ import annotations

import json
import os
import re
from datetime import date, datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

import pandas as pd

import offers
import paths

DATA_DIR = paths.DATA_DIR
RULES_PATH = DATA_DIR / "rules.json"
EVENTS_PATH = DATA_DIR / "events.csv"
EVENT_COLUMNS = ["date", "name", "type", "cmu_event", "source", "school"]
GUIDE_PATHS = {"brand_guide": DATA_DIR / "brand_guide.md", "visual_guide": DATA_DIR / "visual_guide.md"}
SCHOOL_STATUS_TYPES = {"school_semester": "semester", "school_break": "break", "school_finals": "finals"}
RULE_ID_PATTERN = re.compile(r"^[a-z0-9_]{2,40}$")
PLACEHOLDER_MARK = "PLACEHOLDER"
MATCHA_RELAUNCH_DATE = date(2026, 10, 30)  # rule: matcha_relaunch

WEATHER_ASSUMPTION = (
    "weather_class is an assumption based only on the month "
    "(Dec-Feb winter, Mar-May and Sep-Nov temperate, Jun-Aug warm); it is not a forecast"
)


def today() -> date:
    """Today's date. WUSHILAND_TODAY (YYYY-MM-DD) overrides it for tests and demos; otherwise America/New_York."""
    override = os.getenv("WUSHILAND_TODAY", "").strip()
    if override:
        try:
            return date.fromisoformat(override)
        except ValueError:
            raise ValueError(f"WUSHILAND_TODAY must be YYYY-MM-DD, got '{override}'") from None
    return datetime.now(ZoneInfo("America/New_York")).date()


_today = today  # parse_date has a `today` parameter that shadows the function


# ---------- data loading ----------

@lru_cache
def load_rules() -> dict:
    with open(RULES_PATH, encoding="utf-8") as f:
        return json.load(f)


def _save_rules(data: dict) -> None:
    tmp = RULES_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(RULES_PATH)
    load_rules.cache_clear()


def add_rule(rule_id: str, description: str, level: str = "guideline") -> dict:
    """Add a rule. Raises ValueError for a bad or duplicate id or an empty description."""
    if not RULE_ID_PATTERN.match(rule_id):
        raise ValueError("Rule id must be 2-40 characters: lowercase letters, digits and underscores.")
    if not description.strip():
        raise ValueError("Rule description must not be empty.")
    data = json.loads(json.dumps(load_rules()))
    if any(r["id"] == rule_id for r in data["rules"]):
        raise ValueError(f"A rule with id '{rule_id}' already exists.")
    rule = {"id": rule_id, "description": description.strip(), "added": True, "level": level}
    data["rules"].append(rule)
    _save_rules(data)
    return rule


def update_rule(rule_id: str, description: str, level: str | None = None) -> dict:
    """Change a rule's description or level (its id stays). Raises KeyError if missing, ValueError if empty."""
    if not description.strip():
        raise ValueError("Rule description must not be empty.")
    data = json.loads(json.dumps(load_rules()))
    rule = next((r for r in data["rules"] if r["id"] == rule_id), None)
    if rule is None:
        raise KeyError(rule_id)
    rule["description"] = description.strip()
    if level:
        rule["level"] = level
    _save_rules(data)
    return rule


def remove_rule(rule_id: str) -> None:
    """Remove a rule. Raises KeyError if it does not exist."""
    data = json.loads(json.dumps(load_rules()))
    kept = [r for r in data["rules"] if r["id"] != rule_id]
    if len(kept) == len(data["rules"]):
        raise KeyError(rule_id)
    data["rules"] = kept
    _save_rules(data)


@lru_cache
def _calendar() -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / "calendar.csv", dtype=str).fillna("")
    return df.set_index("date")


@lru_cache
def _events() -> pd.DataFrame:
    df = pd.read_csv(EVENTS_PATH, dtype=str).fillna("")
    df["cmu_event"] = df["cmu_event"].str.strip().str.lower() == "true"
    return df


def placeholder_data_active() -> bool:
    """True if any calendar row or event is still a generated placeholder."""
    cal = _calendar()["notes"].str.contains(PLACEHOLDER_MARK).any()
    ev = _events()["name"].str.contains(PLACEHOLDER_MARK).any()
    return bool(cal or ev)


def read_guide(name: str) -> str:
    return GUIDE_PATHS[name].read_text(encoding="utf-8")


def write_guide(name: str, text: str) -> None:
    path = GUIDE_PATHS[name]
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def list_rules() -> dict:
    """Agent tool: the client's business rules, so the model can cite and explain them.

    The model calls this before citing a rule that never appears on a context card (for example
    offer_must_be_on_file), and when the user asks why something was recommended.

    Returns:
        {"rules": [{"id", "description", "level": "must" | "guideline", "added"?: True}, ...]} from
        data/rules.json. `added` marks rules the team added in the app.
    """
    return load_rules()


# ---------- date parsing ----------

def parse_date(value: date | datetime | str, today: date | None = None) -> tuple[date, str | None]:
    """Return (date, note). If the string has no year, code picks the next
    occurrence on or after today and says so in the note."""
    if isinstance(value, datetime):
        return value.date(), None
    if isinstance(value, date):
        return value, None
    text = str(value).strip()
    if not text:
        raise ValueError("Date is empty. Use YYYY-MM-DD, e.g. 2026-11-16.")
    today = today or _today()
    has_year = re.search(r"\b\d{4}\b", text) is not None
    try:
        parsed = pd.to_datetime(text if has_year else f"{text} {today.year}").date()
    except (ValueError, TypeError, OverflowError):
        raise ValueError(f"Could not read date '{text}'. Use YYYY-MM-DD, e.g. 2026-11-16.") from None
    if has_year:
        return parsed, None
    if parsed < today:
        parsed = parsed.replace(year=parsed.year + 1)
    return parsed, f"Year not given in '{text}'; code chose the next occurrence on or after {today.isoformat()}"


# ---------- rule logic ----------

def _season(d: date) -> str:
    return {12: "winter", 1: "winter", 2: "winter",
            3: "spring", 4: "spring", 5: "spring",
            6: "summer", 7: "summer", 8: "summer"}.get(d.month, "fall")


def _hot_drink(d: date) -> bool:
    # rule: hot_drink_season - Nov 15 through end of February
    return (d.month == 11 and d.day >= 15) or d.month in (12, 1, 2)


def _weather_class(d: date) -> str:
    if d.month in (12, 1, 2):
        return "winter"
    if d.month in (6, 7, 8):
        return "warm"
    return "temperate"


def _mode(cmu: str, pitt: str) -> str:
    known = {cmu, pitt} - {"no_data"}
    if not known:
        return "no_data"
    if "finals" in known:
        return "finals"
    if known == {"break"}:
        return "break"
    if "break" in known:
        return "partial_break"
    return "semester"


# ---------- context cards ----------

def get_day_context(value: date | datetime | str, today: date | None = None) -> dict:
    """Agent tool: the context card for one day. Code decides every fact on it; the model only words them.

    Args:
        value: the date as YYYY-MM-DD, or as the user wrote it ("Nov 16"). With no year, code picks the next
            occurrence on or after today and says so in data_notes.
        today: override for "today" (tests only).

    Returns:
        A dict with date, weekday, school_status ({"cmu", "pitt"}: semester / finals / break / no_data), mode,
        season, hot_drink_flag, weather_class (an assumption from the month, not a forecast), events,
        event_dip_flag, catering_flag, rules_triggered (rule ids this day triggers), active_offer_ids,
        assumptions, placeholder_data and data_notes. School periods imported into data/events.csv override
        data/calendar.csv.
    """
    d, date_note = parse_date(value, today)
    key = d.isoformat()
    cal = _calendar()
    data_notes: list[str] = [date_note] if date_note else []

    if key in cal.index:
        row = cal.loc[key]
        cmu, pitt = row["cmu_status"], row["pitt_status"]
        placeholder = PLACEHOLDER_MARK in row["notes"]
        if row["notes"]:
            data_notes.append(row["notes"])
    else:
        cmu = pitt = "no_data"
        placeholder = False
        data_notes.append("No calendar data for this date; school status is unknown")

    ev = _events()
    day_rows = ev[ev["date"] == key]
    for _, r in day_rows[day_rows["type"].isin(SCHOOL_STATUS_TYPES)].iterrows():
        # An imported school calendar wins over calendar.csv, so a new year needs no file editing.
        status = SCHOOL_STATUS_TYPES[r["type"]]
        cmu = status if r["school"] in ("cmu", "both", "") else cmu
        pitt = status if r["school"] in ("pitt", "both", "") else pitt
        data_notes.append(f"{r['name']} ({r['source']})")
    day_events = [
        {"name": r["name"], "type": r["type"], "cmu_event": bool(r["cmu_event"])}
        for _, r in day_rows[~day_rows["type"].isin(SCHOOL_STATUS_TYPES)].iterrows()
    ]
    placeholder = placeholder or any(PLACEHOLDER_MARK in e["name"] for e in day_events)

    hot = _hot_drink(d)
    weather = _weather_class(d)
    dip = any(e["type"] != "culture" for e in day_events)  # a cultural date is a chance to celebrate, not a dip
    culture = any(e["type"] == "culture" for e in day_events)
    catering = any(e["cmu_event"] for e in day_events)

    rules: list[str] = []
    if hot:
        rules.append("hot_drink_season")
    if weather == "winter":
        rules.append("weather_winter")
    elif weather == "temperate":
        rules.append("weather_temperate")
    if dip:
        rules.extend(["event_dip", "event_tie_in"])
    if culture:
        rules.append("community_culture")
    if catering:
        rules.append("catering_cmu_events")
    if "break" in (cmu, pitt):
        rules.append("offseason_gap")
    if d == MATCHA_RELAUNCH_DATE:
        rules.append("matcha_relaunch")

    known_rules = {r["id"] for r in load_rules()["rules"]}
    rules = [r for r in rules if r in known_rules]  # a removed rule is no longer triggered or cited

    return {
        "date": key,
        "weekday": d.strftime("%A"),
        "school_status": {"cmu": cmu, "pitt": pitt},
        "mode": _mode(cmu, pitt),
        "season": _season(d),
        "hot_drink_flag": hot,
        "weather_class": weather,
        "events": day_events,
        "event_dip_flag": dip,
        "catering_flag": catering,
        "rules_triggered": rules,
        "active_offer_ids": [o["id"] for o in offers.get_offers(d)["active"]],
        "assumptions": [WEATHER_ASSUMPTION],
        "placeholder_data": placeholder,
        "data_notes": data_notes,
    }


def get_week_context(start_date: date | datetime | str, today: date | None = None) -> list[dict]:
    """Agent tool: seven context cards in a row, one per day from start_date. The model calls it before planning a week.

    Args:
        start_date: the first day, as YYYY-MM-DD or as the user wrote it ("Dec 8").
        today: override for "today" (tests only).

    Returns:
        A list of 7 get_day_context cards. If code had to choose the year, the first card's data_notes says so.
    """
    start, _ = parse_date(start_date, today)
    cards = [get_day_context(start + timedelta(days=i)) for i in range(7)]
    if not isinstance(start_date, (date, datetime)):
        # Keep the year-resolution note visible on the first card.
        _, note = parse_date(start_date, today)
        if note:
            cards[0]["data_notes"].insert(0, note)
    return cards


MAX_EVENT_DAYS = 62


def get_events(start_date: date | datetime | str, days: int = 7, today: date | None = None) -> dict:
    """Agent tool: the local events and school periods on file for a date range.

    Use it to answer "what's happening" questions or to look further ahead than one week. Planning still needs
    get_week_context, which turns the same events into flags and rules.

    Args:
        start_date: the first day, as YYYY-MM-DD or as the user wrote it ("Dec 8").
        days: how many days to cover, 1 to 62 (default 7).
        today: override for "today" (tests only).

    Returns:
        {"start", "end", "events": [...], "school_periods": [...], "data_notes": [...]}. Each item has date,
        weekday, name, type, school and source. events are city, campus, holiday and culture dates; a CMU
        campus event has cmu_event true (the catering trigger). school_periods are imported semester, finals
        and break days. Only dates in data/events.csv are returned: an empty list means none are on file, not
        that nothing is happening.
    """
    start, note = parse_date(start_date, today)
    days = int(days)
    if not 1 <= days <= MAX_EVENT_DAYS:
        raise ValueError(f"days must be between 1 and {MAX_EVENT_DAYS}, got {days}")
    end = start + timedelta(days=days - 1)
    ev = _events()
    rows = ev[(ev["date"] >= start.isoformat()) & (ev["date"] <= end.isoformat())].sort_values("date")
    events, periods = [], []
    for _, r in rows.iterrows():
        item = {"date": r["date"], "weekday": date.fromisoformat(r["date"]).strftime("%A"), "name": r["name"],
                "type": r["type"], "school": r["school"] or "both", "source": r["source"]}
        if r["type"] in SCHOOL_STATUS_TYPES:
            periods.append(item)
        else:
            events.append({**item, "cmu_event": bool(r["cmu_event"])})
    notes = [note] if note else []
    if not events and not periods:
        notes.append("No events on file for these dates. The team can import more calendars in the Calendars panel.")
    return {"start": start.isoformat(), "end": end.isoformat(), "events": events, "school_periods": periods,
            "data_notes": notes}
