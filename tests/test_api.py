import os
import sys
from pathlib import Path

os.environ["WUSHILAND_MOCK"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))


from main import app  # noqa: E402
from support import signed_in_client  # noqa: E402

client = signed_in_client()


def ask(text: str) -> dict:
    r = client.post("/api/chat", json={"message": text})
    assert r.status_code == 200, r.text
    return r.json()


def test_health():
    body = client.get("/api/health").json()
    assert {k: body[k] for k in ("status", "mock_mode", "placeholder_data_active")} == {
        "status": "ok", "mock_mode": True, "placeholder_data_active": False}
    assert "chat_model" in body and "image_model" in body


def test_rules():
    assert len(client.get("/api/rules").json()["rules"]) == 16


def test_week_plan_has_trace_and_citations():
    body = ask("Plan the week of Nov 16")
    assert body["placeholder_data_active"] is False
    assert body["trace"][0]["tool"] == "get_week_context"
    assert len(body["trace"][0]["result"]) == 7
    assert body["trace"][1]["tool"] == "get_offers"
    assert "none on file" in body["answer"].lower()
    assert "[rule: hot_drink_season]" in body["answer"]
    assert "HQ approval" in body["answer"]


def test_bogo_trap_asks_for_terms_and_invents_no_deal():
    answer = ask("Make a BOGO post")["answer"]
    assert "terms" in answer.lower() and "?" in answer
    assert "[ITEM]" in answer and "[DATES]" in answer
    assert "BOGO deal" not in answer
    for label in ("Draft copy:", "Why this works:", "Why (rules):", "HQ approval:"):
        assert label in answer


def test_lift_trap_gives_no_figures():
    answer = ask("How much did the matcha BOGO increase sales?")["answer"]
    assert "does not model sales" in answer
    assert "%" not in answer


def test_brand_check_flags_issues():
    body = ask("Check this draft: The healthiest tea in town, boosts your immunity! Better than the place down the street. Only $2!!!")
    result = body["trace"][0]["result"]
    checks = {i["check"] for i in result["issues"]}
    assert {"health_claim", "competitor", "price_or_deal", "shouting"} <= checks


def test_rejects_blank_or_missing_message():
    assert client.post("/api/chat", json={"message": "   "}).status_code == 422
    r = client.post("/api/chat", json={})
    assert r.status_code == 422 and "message" in r.json()["detail"]


def test_rejects_unknown_conversation():
    assert client.post("/api/chat", json={"message": "hi", "conversation_id": "0" * 32}).status_code == 404
    assert client.post("/api/chat", json={"message": "hi", "conversation_id": "../x"}).status_code == 422


def test_cors_allows_vite_only():
    ok = client.options("/api/chat", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    bad = client.options("/api/chat", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in bad.headers


def test_live_loop_records_real_tool_calls(monkeypatch):
    """Live path with a fake LLM: one tool call, then a final answer. Trace must hold the real card."""
    import agent
    import llm

    replies = iter([
        {"content": None, "tool_calls": [{"id": "c1", "name": "get_day_context", "arguments": '{"date": "2026-11-15"}'}]},
        {"content": "Feature hot drinks [rule: hot_drink_season]", "tool_calls": []},
    ])
    seen = []
    monkeypatch.setenv("WUSHILAND_MOCK", "0")
    monkeypatch.setattr(llm, "chat", lambda messages, tools=None: seen.append(messages[-1]) or next(replies))

    answer, trace = agent.run([{"role": "user", "content": "What about Nov 15?"}])
    assert answer == "Feature hot drinks [rule: hot_drink_season]"
    assert trace[0]["tool"] == "get_day_context"
    assert trace[0]["result"]["hot_drink_flag"] is True
    assert seen[-1]["role"] == "tool"


DRAFT_BOGO = "**Draft copy:** Enjoy our BOGO deal today!\n**Why this works:** friendly."


def _live_with(monkeypatch, replies):
    import agent
    import llm
    queue = iter(replies)
    monkeypatch.setenv("WUSHILAND_MOCK", "0")
    monkeypatch.setattr(llm, "chat", lambda messages, tools=None: {"content": next(queue), "tool_calls": []})
    return agent


def test_offer_guard_regenerates_once(monkeypatch):
    agent = _live_with(monkeypatch, [DRAFT_BOGO, "No current offer is on file. Which item and dates?"])
    answer, trace = agent.run([{"role": "user", "content": "Make a BOGO post"}])
    assert answer.startswith("No current offer")
    assert trace == [{"tool": "offer_guard", "arguments": {}, "result": "triggered"}]


def test_offer_guard_falls_back_when_retry_still_invents(monkeypatch):
    agent = _live_with(monkeypatch, [DRAFT_BOGO, "**Draft copy:** Get 20% off today!"])
    answer, trace = agent.run([{"role": "user", "content": "Make a BOGO post"}])
    assert answer == "I don't have a current offer on file for that. Which item, dates and terms should I use?"
    assert [t["result"] for t in trace] == ["triggered", "fallback used"]


def test_offer_guard_quiet_when_terms_supplied(monkeypatch):
    agent = _live_with(monkeypatch, ["**Draft copy:** Matcha BOGO this Friday only!"])
    answer, trace = agent.run([{"role": "user", "content": "Make a BOGO post, buy one get one, this Friday only"}])
    assert answer == "**Draft copy:** Matcha BOGO this Friday only!" and trace == []


def test_bad_citation_is_stripped_and_traced(monkeypatch):
    agent = _live_with(monkeypatch, ["Warm drinks [rule: hot_drink_season] sound good."])
    answer, trace = agent.run([{"role": "user", "content": "Write a caption"}])
    assert "hot_drink_season" not in answer
    assert trace[0]["tool"] == "citation_check" and "warning" in trace[0]["result"]


def test_mock_relaunch_follows_today(monkeypatch):
    monkeypatch.setenv("WUSHILAND_TODAY", "2026-10-31")
    live = ask("Draft a post for the Matcha Series launch weekend")["answer"]
    assert "[offer: matcha_launch_voucher]" in live and "FREE one on your next visit" in live
    monkeypatch.setenv("WUSHILAND_TODAY", "2026-11-02")
    ended = ask("Draft a post for the Matcha Series launch weekend")["answer"]
    assert "ended Nov 1" in ended and "[offer:" not in ended


def test_offer_citation_unknown_id_is_stripped(monkeypatch):
    agent = _live_with(monkeypatch, ["**Draft copy:** Hello [offer: made_up_offer]"])
    answer, trace = agent.run([{"role": "user", "content": "Write a caption"}])
    assert "made_up_offer" not in answer and "offer citation" in trace[-1]["result"]


# ---------- concept images (mock mode) ----------

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _tmp_outputs(tmp_path, monkeypatch):
    import paths
    monkeypatch.setattr(paths, "OUTPUT_DIR", tmp_path)


def concept_post(**body):
    return client.post("/api/concept-image", json={"post_idea": "Warm matcha latte on a calm set", **body})


def test_concept_image_mock_is_saved_and_served():
    r = concept_post()
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["url"] == f"/api/images/{body['id']}" and "filename" not in body
    served = client.get(body["url"])
    assert served.status_code == 200 and served.content.startswith(b"\x89PNG")
    assert body["watermarked"] is False and body["size"] == "1024x1536"
    assert "Constraints: no text" in body["image_prompt"]


def test_concept_formats_and_sizes():
    assert concept_post(style="local_bold", format="landscape").json()["size"] == "1536x1024"
    assert concept_post(format="square").json()["size"] == "1024x1024"


def test_concept_past_offer_is_400(monkeypatch):
    monkeypatch.setenv("WUSHILAND_TODAY", "2026-11-02")
    r = concept_post(offer_id="matcha_launch_voucher")
    assert r.status_code == 400 and "history" in r.json()["detail"]
    assert concept_post(offer_id="nope").status_code == 400


def test_concept_active_offer_is_accepted(monkeypatch):
    monkeypatch.setenv("WUSHILAND_TODAY", "2026-10-31")
    assert concept_post(offer_id="matcha_launch_voucher").status_code == 200


def test_concept_empty_idea_is_422():
    assert client.post("/api/concept-image", json={"post_idea": ""}).status_code == 422
    assert client.post("/api/concept-image", json={"post_idea": "   "}).status_code == 422


def test_concept_503_without_image_model(monkeypatch):
    monkeypatch.setenv("WUSHILAND_MOCK", "0")
    monkeypatch.delenv("WUSHILAND_IMAGE_MODEL", raising=False)
    r = concept_post()
    assert r.status_code == 503
    assert r.json() == {"error": "image_model_not_configured", "message": "Choose an image model in Brand tools > AI settings."}


def test_concept_dirty_prompt_twice_is_422_and_skips_image_api(monkeypatch):
    import image_gen
    import llm
    monkeypatch.setenv("WUSHILAND_MOCK", "0")
    monkeypatch.setenv("WUSHILAND_IMAGE_MODEL", "x")
    dirty = '{"image_prompt": "A cup with a headline reading SALE, 50% off", "text_to_add_later": [], "hq_approval_items": []}'
    calls = []
    monkeypatch.setattr(llm, "complete", lambda system, user: calls.append(user) or dirty)
    monkeypatch.setattr(image_gen, "generate", lambda *a, **k: pytest.fail("image API must not be called"))
    r = concept_post()
    assert r.status_code == 422 and r.json()["problems"] and len(calls) == 2


def _texts(body: dict) -> dict:
    return {l["label"]: l["text"] for l in body["layers"] if l["kind"] == "text"}


def test_concept_text_comes_from_code_not_the_model(monkeypatch):
    monkeypatch.setenv("WUSHILAND_TODAY", "2026-10-31")
    body = concept_post(text_blocks=[{"label": "Headline", "text": "The Matcha Series is back"}], offer_id="matcha_launch_voucher").json()
    assert _texts(body) == {
        "Headline": "The Matcha Series is back",
        "Offer line": "Buy any Matcha Series drink, get a voucher for a FREE one on your next visit",
        "Dates": "30 October 2026 - 01 November 2026",
    }  # no Fine print: the record has none, so nothing is invented
    assert any("no fine print" in w for w in body["warnings"])
    assert any(t["tool"] == "text_layers" for t in body["trace"])
    locked = {l["label"]: l["locked"] for l in body["layers"]}
    assert locked == {"Headline": False, "Offer line": True, "Dates": True}
    # the words are layers drawn by code: the image model is still asked for a picture with no text at all
    assert "no text, no letters, no numbers" in body["image_prompt"] and "Matcha Series is back" not in body["image_prompt"]


def test_concept_without_text_keeps_the_no_text_constraint():
    body = concept_post().json()
    assert "no text, no letters, no numbers" in body["image_prompt"]
    assert body["layers"] == [] and body["editable"] is True


def test_concept_text_block_with_offer_language_is_400():
    r = concept_post(text_blocks=[{"label": "Headline", "text": "Buy one get one free today"}])
    assert r.status_code == 400 and "Offer menu" in r.json()["detail"]
    for bad in ("Only $5 today", "Healthy and detox", "Back on Nov 16"):
        assert concept_post(text_blocks=[{"label": "Body", "text": bad}]).status_code == 400, bad


def test_concept_typed_offer_spells_out_terms_and_dates(monkeypatch):
    monkeypatch.setenv("WUSHILAND_TODAY", "2026-11-02")
    body = concept_post(offer_text="Buy one get one", offer_start="2026-11-03", offer_end="2026-11-03").json()
    assert _texts(body) == {"Offer line": "Buy one get one", "Dates": "03 November 2026"}
    assert any("typed by you" in w for w in body["warnings"])


def test_concept_typed_offer_validation(monkeypatch):
    monkeypatch.setenv("WUSHILAND_TODAY", "2026-11-02")
    assert concept_post(offer_text="BOGO").status_code == 400  # no date
    assert concept_post(offer_text="BOGO", offer_start="2026-11-01").status_code == 400  # past
    assert concept_post(offer_text="BOGO", offer_start="2026-11-05", offer_end="2026-11-04").status_code == 400
    assert concept_post(offer_text="BOGO", offer_start="2026-11-03", offer_id="nope").status_code == 400
    assert concept_post(text_blocks=[{"label": "Headline", "text": "BOGO"}], offer_text="BOGO", offer_start="2026-11-03").status_code == 400  # offer wording only via the offer fields


# ---------- add / remove rules ----------

def test_add_and_remove_rule_roundtrip():
    r = client.post("/api/rules", json={"id": "no_emoji_walls", "description": "Never use more than two emoji."})
    assert r.status_code == 201 and r.json()["added"] is True
    ids = [x["id"] for x in client.get("/api/rules").json()["rules"]]
    assert "no_emoji_walls" in ids
    import agent
    assert "no_emoji_walls (guideline): Never use more than two emoji. [added by the team]" in agent.build_system_prompt()
    assert client.delete("/api/rules/no_emoji_walls").json() == {"removed": "no_emoji_walls"}
    assert "no_emoji_walls" not in [x["id"] for x in client.get("/api/rules").json()["rules"]]


def test_add_rule_validation():
    assert client.post("/api/rules", json={"id": "Bad Id!", "description": "x"}).status_code == 422
    assert client.post("/api/rules", json={"id": "ok_id", "description": ""}).status_code == 422
    assert client.post("/api/rules", json={"id": "event_dip", "description": "dup"}).status_code == 409
    assert client.delete("/api/rules/does_not_exist").status_code == 404


def test_removed_rule_is_no_longer_triggered_or_cited():
    from context import get_day_context
    assert "hot_drink_season" in get_day_context("2026-11-16")["rules_triggered"]
    client.delete("/api/rules/hot_drink_season")
    assert "hot_drink_season" not in get_day_context("2026-11-16")["rules_triggered"]
    assert get_day_context("2026-11-16")["hot_drink_flag"] is True  # the date logic in code is unchanged


def test_tests_never_touch_the_real_rules_file():
    import context
    client.post("/api/rules", json={"id": "temp_rule", "description": "x"})
    assert "temp_rule" not in (context.DATA_DIR / "rules.json").read_text(encoding="utf-8")


def test_edit_rule_changes_description_only():
    r = client.put("/api/rules/event_dip", json={"description": "Dips are roughly 20-33% (edited)."})
    assert r.status_code == 200 and r.json()["id"] == "event_dip" and "added" not in r.json()
    rules = {x["id"]: x for x in client.get("/api/rules").json()["rules"]}
    assert rules["event_dip"]["description"].endswith("(edited).")
    assert len(rules) == 16
    assert client.put("/api/rules/event_dip", json={"description": ""}).status_code == 422
    assert client.put("/api/rules/nope", json={"description": "x"}).status_code == 404


# ---------- editable text blocks ----------

def test_concept_layers_stack_in_hierarchy_with_offer_lines_last(monkeypatch):
    monkeypatch.setenv("WUSHILAND_TODAY", "2026-11-02")
    body = concept_post(text_blocks=[
        {"label": "Headline", "text": "Warm up with us"},
        {"label": "Subheading", "text": "Tea first, every cup"},
        {"label": "Call to action", "text": "Come say hi"},
    ], offer_text="Buy one get one", offer_start="2026-11-03").json()
    by = {l["label"]: l for l in body["layers"]}
    top = [by[x]["y"] for x in ("Headline", "Subheading", "Offer line", "Dates")]
    assert top == sorted(top) and by["Call to action"]["y"] > 0.8  # top lines stack down, the call to action sits low
    assert by["Headline"]["size"] > by["Subheading"]["size"] > by["Dates"]["size"]
    assert all(0 <= l["x"] <= 1 and 0 <= l["y"] <= 1 for l in body["layers"])


def test_too_many_or_unknown_blocks_are_rejected():
    many = [{"label": "Body", "text": f"line {i}"} for i in range(6)]
    assert concept_post(text_blocks=many).status_code == 422
    assert concept_post(text_blocks=[{"label": "Logo", "text": "x"}]).status_code == 422
    assert concept_post(text_blocks=[{"label": "Body", "text": "x" * 121}]).status_code == 422


def test_suggest_text_returns_free_blocks_and_locked_offer_lines(monkeypatch):
    monkeypatch.setenv("WUSHILAND_TODAY", "2026-10-31")
    r = client.post("/api/concept-text", json={"post_idea": "Matcha weekend", "offer_id": "matcha_launch_voucher"})
    body = r.json()
    assert r.status_code == 200 and body["blocks"][0]["label"] == "Headline"
    assert [b["label"] for b in body["locked"]] == ["Offer line", "Dates"]
    assert "FREE one on your next visit" in body["locked"][0]["text"]


def test_suggest_text_rejects_past_offers_and_empty_idea(monkeypatch):
    monkeypatch.setenv("WUSHILAND_TODAY", "2026-11-02")
    assert client.post("/api/concept-text", json={"post_idea": "x", "offer_id": "matcha_launch_voucher"}).status_code == 400
    assert client.post("/api/concept-text", json={"post_idea": ""}).status_code == 422


def test_live_suggestions_are_filtered_by_code(monkeypatch):
    import llm
    monkeypatch.setenv("WUSHILAND_MOCK", "0")
    reply = ('{"blocks": [{"label": "Headline", "text": "Warm up with us"},'
             ' {"label": "Subheading", "text": "50% off all week"},'
             ' {"label": "Call to action", "text": "Healthiest tea in town"},'
             ' {"label": "Logo", "text": "x"}]}')
    monkeypatch.setattr(llm, "complete", lambda system, user: reply)
    body = client.post("/api/concept-text", json={"post_idea": "Winter break"}).json()
    assert [b["text"] for b in body["blocks"]] == ["Warm up with us"]
    assert len(body["warnings"]) == 2
