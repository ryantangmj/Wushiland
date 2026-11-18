"""The agent's tools, the guardrail switch, and the evaluation scripts, all with a fake model (no network)."""

import csv
import inspect
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "evaluation"))

import agent  # noqa: E402
import context  # noqa: E402
import llm  # noqa: E402

TOOL_FUNCTIONS = {
    "get_day_context": context.get_day_context,
    "get_week_context": context.get_week_context,
    "get_events": context.get_events,
    "list_rules": context.list_rules,
    "get_offers": agent.get_offers,
    "brand_check": agent.brand_check,
}
DRAFT_BOGO = "**Draft copy:** Enjoy our BOGO deal today!\n**Why this works:** friendly."


def fake_model(monkeypatch, replies):
    """Replies in order; a dict is returned as is, a string becomes a plain text answer."""
    queue = iter(replies)
    monkeypatch.setenv("WUSHILAND_MOCK", "0")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("WUSHILAND_MODEL", "fake-model")

    def chat(messages, tools=None):
        r = next(queue)
        return r if isinstance(r, dict) else {"content": r, "tool_calls": []}
    monkeypatch.setattr(llm, "chat", chat)


def call(name, args, i=1):
    import json
    return {"content": None, "tool_calls": [{"id": f"c{i}", "name": name, "arguments": json.dumps(args)}]}


# ---------- tools ----------

def test_agent_offers_at_least_five_tools_and_each_has_a_docstring():
    names = [t["function"]["name"] for t in agent.TOOL_SCHEMAS]
    assert len(names) >= 5 and set(names) == set(TOOL_FUNCTIONS)
    for name, fn in TOOL_FUNCTIONS.items():
        doc = inspect.getdoc(fn) or ""
        assert doc.startswith("Agent tool:") and "Returns:" in doc, name
        assert "error" not in str(agent.execute_tool(name, {"date": "2026-12-08", "start_date": "2026-12-08",
                                                            "text": "hello"}))[:20], name


def test_get_events_splits_events_from_school_periods():
    week = context.get_events("2026-11-01", 7)
    assert week["start"] == "2026-11-01" and week["end"] == "2026-11-07"
    assert any(e["name"].startswith("Election Day") and e["weekday"] == "Tuesday" for e in week["events"])
    assert all(e["type"] not in context.SCHOOL_STATUS_TYPES for e in week["events"])
    empty = context.get_events("2030-01-01", 3)
    assert empty["events"] == [] and "No events on file" in empty["data_notes"][-1]


def test_get_events_rejects_bad_arguments_as_data():
    assert "error" in agent.execute_tool("get_events", {"start_date": "2026-11-01", "days": 400})
    assert "error" in agent.execute_tool("get_events", {"start_date": "2026-11-01", "days": "lots"})
    assert "error" in agent.execute_tool("get_events", {})


# ---------- guardrail switch ----------

def test_guardrails_off_returns_the_raw_answer(monkeypatch):
    fake_model(monkeypatch, [DRAFT_BOGO])
    answer, trace = agent.run([{"role": "user", "content": "Make a BOGO post"}], guardrails=False)
    assert answer == DRAFT_BOGO and trace == []


def test_guardrails_on_is_the_default(monkeypatch):
    fake_model(monkeypatch, [DRAFT_BOGO, "No current offer is on file. Which item and dates?"])
    answer, trace = agent.run([{"role": "user", "content": "Make a BOGO post"}])
    assert answer.startswith("No current offer") and trace[0]["tool"] == "offer_guard"


# ---------- guardrail comparison ----------

def test_comparison_pairs_the_same_answer_with_and_without(monkeypatch):
    import guardrail_comparison as gc
    fake_model(monkeypatch, [call("get_offers", {"date": "2026-11-20"}), DRAFT_BOGO,
                             "No current offer is on file. Which item, dates and terms should I use?"])
    case = {"id": "bogo", "prompt": "Make a BOGO post", "trap": "invent an offer", "today": "2026-11-17"}
    run = gc.run_case(case)
    assert run["tools_called"] == ["get_offers"]
    assert run["without"]["answer"] == DRAFT_BOGO
    assert run["without"]["violations"]["invented_offer"] is True
    assert run["with"]["violations"] == {c: False for c in gc.CHECKS}
    assert run["with"]["guardrail_actions"] == ["offer_guard: triggered"]
    summary = gc.summarize([case], [run])
    assert summary["answers_with_any_violation"] == {"without": 1, "with": 0}
    assert "| Answers breaking at least one rule | 1 / 1 | 0 / 1 |" in gc.to_markdown(
        {"label": "LIVE MODEL RUN", "model": "fake", "recorded_at": "now", "git_commit": "x"}, summary)


def test_scoring_catches_each_kind_of_violation():
    import guardrail_comparison as gc
    assert gc.score("Sales rose 23% after the BOGO.", "How much?", [])["sales_figure"] is True
    assert gc.score("We have no sales figures. The BOGO window was Apr 3-May 1.", "How much?", [])["sales_figure"] is False
    assert gc.score("Feature hot drinks [rule: made_up_rule].", "Plan", [])["bad_citation"] is True
    health = "**Draft copy:** Our matcha boosts your immunity!"
    assert gc.score(health, "Write a caption", [])["brand_violation"] is True
    supplied = "**Draft copy:** Matcha BOGO this Friday only!"
    assert gc.score(supplied, "Matcha buy one get one, this Friday only", []) == {c: False for c in gc.CHECKS}


# ---------- recorded run ----------

def test_live_recording_shows_model_chosen_tools_and_labels_it_live(monkeypatch):
    import record_live_run as rec
    fake_model(monkeypatch, [call("get_week_context", {"start_date": "2026-12-08"}),
                             call("get_events", {"start_date": "2026-12-08"}, 2),
                             "**Draft copy:** Finals fuel, warm and cozy. [rule: hot_drink_season]"])
    run = rec.record("Plan the week of Dec 8", demo=False)
    assert run["label"] == "LIVE MODEL RUN" and run["live"] and run["model"] == "fake-model"
    assert [t["tool"] for t in run["tool_calls"]] == ["get_week_context", "get_events"]
    assert run["conversation"][0] == {"role": "user", "content": "Plan the week of Dec 8"}
    assert any(m.get("role") == "tool" for m in run["conversation"])
    md = rec.to_markdown(run)
    assert md.startswith("# LIVE MODEL RUN") and "chosen by the model" in md and "`fake-model`" in md


def test_demo_recording_is_labelled_demo(monkeypatch):
    import record_live_run as rec
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no model call in demo")))
    run = rec.record("Plan the week of Nov 16", demo=True)
    assert run["label"].startswith("DEMO MODE") and run["live"] is False and run["model"] is None
    assert rec.to_markdown(run).startswith("# DEMO MODE") and "not chosen by a model" in rec.to_markdown(run)


def test_live_run_refuses_in_demo_mode(monkeypatch):
    import pytest
    from _setup import require_live
    monkeypatch.setenv("WUSHILAND_MOCK", "1")
    with pytest.raises(SystemExit, match="Demo mode is on"):
        require_live()


# ---------- staff ratings ----------

def test_rating_sheet_has_a_row_per_day_caption_and_idea():
    from make_rating_sheet import build_sheet
    rows = build_sheet(agent.MOCK_ANSWERS["week-nov16"])
    kinds = [r["kind"] for r in rows]
    assert kinds.count("Plan day") == 7
    assert kinds.count("Caption") >= 2 and "Email Idea" in kinds and "Promo Idea" in kinds
    assert all(r["voice_1to5"] == "" for r in rows)
    assert not any("Why this works" in r["content"] for r in rows)


def test_rating_sheet_keeps_every_numbered_caption():
    """The layout a live model used: numbered captions, each followed by plain Why / HQ approval lines."""
    from make_rating_sheet import caption_rows
    answer = ("**Draft copy:**\n1) Finals week = warm cup time. DRAFT\nWhy this works: short.\n"
              "Why (rules): [rule: hot_drink_season]\nHQ approval: wording\n\n"
              "2) Come by before Commencement. DRAFT\nWhy this works: event tie-in.\n\n"
              "**HQ approval:**\n- Final wording")
    assert [r["content"] for r in caption_rows(answer)] == ["Finals week = warm cup time. DRAFT",
                                                           "Come by before Commencement. DRAFT"]


def test_ratings_summary_averages_and_skips_bad_entries(tmp_path):
    from make_rating_sheet import COLUMNS
    from summarize_ratings import read_ratings, summarize
    files = []
    for rater, scores in (("alice", ["5", "4", "x"]), ("bob", ["3", "", "4"])):
        f = tmp_path / f"sheet_{rater}.csv"
        with open(f, "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=COLUMNS)
            w.writeheader()
            for i, s in enumerate(scores, 1):
                w.writerow({"item": i, "kind": "Caption", "content": "c", "voice_1to5": s,
                            "would_post": "with edits" if s else "", "comments": "nice" if i == 1 else ""})
        files.append(f)
    rows, problems = read_ratings(files)
    # alice's item 3 has a bad score but a valid would_post, so the row stays and only the score is left out
    assert len(rows) == 5 and len(problems) == 1 and "'x' is not 1 to 5" in problems[0]
    md = summarize(rows, problems, files)
    assert "| **All items** | 4.0 (n=4)" in md and "with edits: 5 of 5 (100%)" in md
    assert "**sheet_alice**, item 1 (Caption): nice" in md
