import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import pytest  # noqa: E402

from context import get_day_context, get_week_context, list_rules, parse_date, today  # noqa: E402


def test_hot_drink_starts_nov_15():
    assert get_day_context("2026-11-14")["hot_drink_flag"] is False
    nov15 = get_day_context("2026-11-15")
    assert nov15["hot_drink_flag"] is True
    assert "hot_drink_season" in nov15["rules_triggered"]


def test_hot_drink_runs_through_february():
    assert get_day_context("2027-02-28")["hot_drink_flag"] is True
    assert get_day_context("2027-03-01")["hot_drink_flag"] is False


def test_break_day():
    card = get_day_context("2026-12-23")
    assert card["school_status"] == {"cmu": "break", "pitt": "break"}
    assert card["mode"] == "break"
    assert "offseason_gap" in card["rules_triggered"]
    assert card["placeholder_data"] is False


def test_cmu_event_flags_dip_and_catering():
    card = get_day_context("2027-04-16")  # CMU Spring Carnival
    assert card["events"] and card["events"][0]["cmu_event"] is True
    assert card["event_dip_flag"] is True
    assert card["catering_flag"] is True
    assert {"event_dip", "catering_cmu_events"} <= set(card["rules_triggered"])


def test_non_cmu_event_flags_dip_only():
    card = get_day_context("2026-12-13")  # Pitt December Commencement
    assert card["event_dip_flag"] is True
    assert card["catering_flag"] is False
    assert "catering_cmu_events" not in card["rules_triggered"]


def test_unknown_date_is_no_data():
    card = get_day_context("2027-09-15")  # calendar ends 2027-08-31
    assert card["school_status"] == {"cmu": "no_data", "pitt": "no_data"}
    assert card["mode"] == "no_data"
    assert card["events"] == []
    assert card["weather_class"] == "temperate"


def test_today_override_and_default(monkeypatch):
    monkeypatch.setenv("WUSHILAND_TODAY", "2026-11-02")
    assert today() == date(2026, 11, 2)
    d, _ = parse_date("Nov 1")  # before the overridden today, so next year
    assert d == date(2027, 11, 1)
    monkeypatch.delenv("WUSHILAND_TODAY")
    assert isinstance(today(), date)
    monkeypatch.setenv("WUSHILAND_TODAY", "nonsense")
    with pytest.raises(ValueError, match="WUSHILAND_TODAY"):
        today()


def test_card_lists_active_offer_ids():
    assert get_day_context("2026-10-31")["active_offer_ids"] == ["matcha_launch_voucher"]
    assert get_day_context("2026-11-02")["active_offer_ids"] == []


def test_card_keys_and_weather_assumption():
    card = get_day_context("2026-11-16")
    for key in ("date", "weekday", "school_status", "season", "hot_drink_flag", "weather_class",
                "events", "event_dip_flag", "catering_flag", "rules_triggered"):
        assert key in card
    assert card["weekday"] == "Monday"
    assert any("assumption" in a for a in card["assumptions"])


def test_week_has_seven_consecutive_days():
    week = get_week_context("2026-11-16")
    assert [c["date"] for c in week] == [f"2026-11-{d}" for d in range(16, 23)]


def test_year_resolved_by_code():
    d, note = parse_date("Nov 16", today=date(2026, 10, 30))
    assert d == date(2026, 11, 16) and note
    d, _ = parse_date("Jul 5", today=date(2026, 10, 30))
    assert d == date(2027, 7, 5)


def test_bad_date_raises_clear_error():
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        get_day_context("not a date")


def test_list_rules_has_all_ids():
    ids = {r["id"] for r in list_rules()["rules"]}
    assert ids == {"event_dip", "hot_drink_season", "weather_winter", "weather_temperate",
                   "catering_cmu_events", "offseason_gap", "matcha_relaunch",
                   "matcha_beat_cheese_foam", "promo_before_after", "offer_must_be_on_file",
                   "promo_fine_print", "hq_style_vs_local_style", "wushiland_yellow",
                   "logo_unaltered", "event_tie_in", "community_culture"}
