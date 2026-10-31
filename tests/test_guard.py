import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from agent import draft_copy_text, unsupported_offer  # noqa: E402

TODAY = date(2026, 11, 2)  # launch voucher ended Nov 1
DRAFT = "**Draft copy:** Enjoy our BOGO deal today! Come say hi 🧋\n**Why this works:** Friendly.\n**Why (rules):** none"
NO_TERMS = ["Make a BOGO post"]
WITH_TERMS = ["Make a BOGO post for the matcha series, buy one get one, this Friday only"]


def cited(offer_id: str) -> str:
    return DRAFT.replace("today!", f"today! [offer: {offer_id}]")


def test_offer_language_without_terms_or_citation_is_flagged():
    assert unsupported_offer(DRAFT, NO_TERMS, on_date=TODAY) is True


def test_same_copy_with_user_supplied_terms_is_allowed():
    assert unsupported_offer(DRAFT, WITH_TERMS, on_date=TODAY) is False
    assert unsupported_offer(DRAFT, [*WITH_TERMS, "make it shorter"], on_date=TODAY) is False


def test_citing_an_active_offer_is_allowed():
    assert unsupported_offer(cited("matcha_launch_voucher"), NO_TERMS, on_date=date(2026, 10, 31)) is False


def test_citing_an_upcoming_offer_is_allowed():
    assert unsupported_offer(cited("matcha_launch_voucher"), NO_TERMS, on_date=date(2026, 10, 29)) is False


def test_citing_a_past_offer_is_flagged():
    assert unsupported_offer(cited("matcha_launch_voucher"), NO_TERMS, on_date=TODAY) is True
    assert unsupported_offer(cited("matcha_bogo_2026_02_27"), NO_TERMS, on_date=TODAY) is True


def test_unknown_offer_id_does_not_count():
    assert unsupported_offer(cited("made_up"), NO_TERMS, on_date=TODAY) is True


def test_past_date_lookup_cannot_launder_a_past_offer():
    trace = [{"tool": "get_offers", "arguments": {}, "result": {"date": "2026-02-27", "active": []}}]
    assert unsupported_offer(cited("matcha_bogo_2026_02_27"), NO_TERMS, trace, on_date=TODAY) is True


def test_analysis_outside_draft_copy_is_not_checked():
    analysis = ("Past BOGO promotions happened; the Feb matcha BOGO was a deal with a free drink.\n"
                "**Draft copy:** Matcha season, the Wushiland way 🍵\n**Why (rules):** none")
    assert unsupported_offer(analysis, NO_TERMS, on_date=TODAY) is False
    assert unsupported_offer("The last BOGO was a deal in February.", NO_TERMS, on_date=TODAY) is False


def test_placeholder_template_and_questions_are_allowed():
    ask = '**Draft copy:** "[ITEM] is on offer [DATES]. [TERMS]. Is it a BOGO?"\n**Why this works:** short.'
    assert unsupported_offer(ask, NO_TERMS, on_date=TODAY) is False


def test_other_offer_wording_is_flagged_in_draft_copy():
    for text in ("Get 20% off any drink!", "Buy one, get one this week", "Free topping with every cup", "Use our coupon",
                 "Any drink for $5", "B2G1 all week", "Grab your voucher", "2 for 1 today"):
        assert unsupported_offer(f"**Draft copy:** {text}", ["write a post"], on_date=TODAY) is True, text


def test_plain_post_is_allowed():
    assert unsupported_offer("**Draft copy:** Feel free to stop by for a hot milk tea.", ["write a post"], on_date=TODAY) is False


def test_numbered_captions_each_checked_and_why_lines_skipped():
    answer = ("**Draft copy:**\n1. \"Hot tea season ☕\"\n   Why this works: avoids any deal or free offer.\n"
              "2. \"BOGO today!\"\n   Why this works: x\n**HQ approval:** y")
    assert "BOGO" in draft_copy_text(answer) and "avoids" not in draft_copy_text(answer)
    assert unsupported_offer(answer, NO_TERMS, on_date=TODAY) is True


def test_casual_wording_counts_as_supplying_terms():
    msg = ["Make a BOGO post",
           "Matcha latte BOGO starting tmr and ending on wed, try to pitch it for students saying to recharge for the week"]
    assert unsupported_offer("**Draft copy:** Matcha latte BOGO until Wed! Recharge 🍵", msg, on_date=TODAY) is False
    assert unsupported_offer("**Draft copy:** BOGO matcha, tmrw only", ["bogo matcha tmrw only"], on_date=TODAY) is False


def test_offer_word_without_any_terms_still_flagged():
    assert unsupported_offer(DRAFT, ["Make a BOGO post", "make it punchy"], on_date=TODAY) is True


def test_draft_label_with_a_note_is_still_found():
    answer = "**Draft copy (no offer):** BOGO matcha today!\n**Why (rules):** none"
    assert draft_copy_text(answer).strip() == "BOGO matcha today!"
