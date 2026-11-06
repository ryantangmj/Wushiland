import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from context import today  # noqa: E402
from offers import get_offers, load_offers  # noqa: E402


def ids(items):
    return [o["id"] for o in items]


def test_launch_voucher_active_on_oct_31(monkeypatch):
    monkeypatch.setenv("WUSHILAND_TODAY", "2026-10-31")
    found = get_offers(today())
    assert ids(found["active"]) == ["matcha_launch_voucher"]
    assert found["active"][0]["confirmed"] is True
    assert "matcha_launch_voucher" not in ids(found["recent_past"])


def test_nothing_active_on_nov_2_and_launch_offer_is_recent_past(monkeypatch):
    monkeypatch.setenv("WUSHILAND_TODAY", "2026-11-02")
    found = get_offers(today())
    assert found["active"] == [] and ids(found["upcoming"]) == ["keychain_10_off_2027_02"]
    assert "matcha_launch_voucher" in ids(found["recent_past"])


def test_offer_ending_day_before_is_not_active():
    for o in load_offers()["offers"]:
        from datetime import date, timedelta
        after = date.fromisoformat(o["end"]) + timedelta(days=1)
        assert o["id"] not in ids(get_offers(after)["active"])
        assert o["id"] in ids(get_offers(date.fromisoformat(o["end"]))["active"])


def test_upcoming_and_old_history():
    found = get_offers("2026-10-29")
    assert ids(found["upcoming"]) == ["matcha_launch_voucher", "keychain_10_off_2027_02"]
    far = get_offers("2028-03-01")  # more than 365 days after every offer ended
    assert far["recent_past"] == [] and far["active"] == []
