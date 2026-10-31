import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from agent import validate_citations  # noqa: E402
from context import get_day_context, list_rules  # noqa: E402

RULES = list_rules()
CARD_TRACE = [{"tool": "get_day_context", "arguments": {}, "result": get_day_context("2026-11-16")}]


def test_valid_triggered_id_is_kept():
    answer = "Feature hot drinks [rule: hot_drink_season]."
    cleaned, warnings = validate_citations(answer, RULES, CARD_TRACE)
    assert cleaned == answer and warnings == []


def test_unknown_id_is_stripped():
    cleaned, warnings = validate_citations("Nice idea [rule: made_up_rule].", RULES, CARD_TRACE)
    assert "made_up_rule" not in cleaned and cleaned == "Nice idea."
    assert warnings and "not in rules.json" in warnings[0]


def test_untriggered_id_is_stripped():
    # event_dip is a real rule but Nov 16 has no event.
    cleaned, warnings = validate_citations("Expect a dip [rule: event_dip] on this day.", RULES, CARD_TRACE)
    assert "event_dip" not in cleaned
    assert warnings and "not triggered" in warnings[0]


def test_list_rules_call_allows_any_known_id():
    trace = [*CARD_TRACE, {"tool": "list_rules", "arguments": {}, "result": RULES}]
    answer = "Matcha relaunches [rule: matcha_relaunch]."
    assert validate_citations(answer, RULES, trace) == (answer, [])


def test_bare_rule_pattern_and_no_trace():
    cleaned, warnings = validate_citations("Because rule: hot_drink_season applies.", RULES, [])
    assert "hot_drink_season" not in cleaned and len(warnings) == 1


def test_only_bad_ids_are_removed():
    answer = "A [rule: hot_drink_season] B [rule: event_dip] C"
    cleaned, warnings = validate_citations(answer, RULES, CARD_TRACE)
    assert "[rule: hot_drink_season]" in cleaned and "event_dip" not in cleaned and len(warnings) == 1
