import io
import os
import sys
from pathlib import Path

os.environ["WUSHILAND_MOCK"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import pytest  # noqa: E402
from PIL import Image  # noqa: E402

import assets  # noqa: E402
import calendars  # noqa: E402
import concept  # noqa: E402
import paths  # noqa: E402
from brand import brand_check  # noqa: E402
from context import get_day_context  # noqa: E402
from main import app  # noqa: E402
from support import signed_in_client  # noqa: E402

client = signed_in_client()


def png(size=(400, 100), color=(0, 0, 0, 255)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", size, color).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture(autouse=True)
def _tmp_assets(tmp_path, monkeypatch):
    monkeypatch.setattr(assets, "ASSETS_DIR", tmp_path / "assets")
    monkeypatch.setattr(paths, "OUTPUT_DIR", tmp_path / "out")


def upload(name="My Logo!.png", data=None, kind="logos"):
    return client.post(f"/api/assets/{kind}", files={"file": (name, data or png(), "image/png")})


# ---------- assets ----------

def test_upload_list_fetch_delete_keeps_bytes():
    data = png()
    r = upload(data=data)
    assert r.status_code == 201 and r.json()["name"] == "my_logo.png"
    assert client.get("/api/assets").json()["logos"][0]["name"] == "my_logo.png"
    assert client.get("/api/assets/logos/my_logo.png").content == data
    assert upload(data=data).json()["name"] == "my_logo_2.png"
    assert client.delete("/api/assets/logos/my_logo.png").status_code == 200
    assert client.get("/api/assets/logos/my_logo.png").status_code == 404


def test_upload_rejects_non_images_and_bad_kinds():
    assert upload(data=b"<script>not an image</script>").status_code == 400
    assert upload(kind="secrets").status_code == 400


def test_path_traversal_is_refused():
    for name in ("..", "../rules.json", ".env"):
        with pytest.raises(assets.AssetError):
            assets.asset_path("logos", name)


def test_logo_layer_starts_in_the_corner_at_the_usual_width():
    path = assets.ASSETS_DIR / "logos" / "l.png"
    path.parent.mkdir(parents=True)
    path.write_bytes(png((400, 100), (10, 20, 30, 255)))
    layer, warnings = assets.logo_layer(Image.new("RGB", (1000, 1000), "white"), path, "top_left")
    assert warnings == []
    assert layer == {"id": "logo", "kind": "logo", "name": "l.png", "x": assets.LOGO_MARGIN, "y": assets.LOGO_MARGIN,
                     "w": assets.LOGO_WIDTH}
    layer, _ = assets.logo_layer(Image.new("RGB", (1000, 2000), "white"), path, "bottom_right")
    assert layer["x"] == 1 - assets.LOGO_WIDTH - assets.LOGO_MARGIN
    assert layer["y"] == (2000 - 55 - 40) / 2000  # the height follows the width: 220 x 55


def test_small_logo_is_not_enlarged_and_low_contrast_warns():
    path = assets.ASSETS_DIR / "logos" / "s.png"
    path.parent.mkdir(parents=True)
    path.write_bytes(png((50, 20)))
    layer, warnings = assets.logo_layer(Image.new("RGB", (1000, 1000), "black"), path, "bottom_center")
    assert layer["w"] == 0.05
    assert any("small" in w for w in warnings) and any("hard to see" in w for w in warnings)


def test_concept_adds_logo_as_a_layer_and_says_so_in_the_trace():
    upload("logo.png", png((400, 100), (255, 0, 0, 255)))
    r = client.post("/api/concept-image", json={"post_idea": "Warm tea", "logo": "logo.png", "logo_position": "bottom_left"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert any(t["tool"] == "logo_overlay" for t in body["trace"])
    assert [l["name"] for l in body["layers"] if l["kind"] == "logo"] == ["logo.png"]
    img = Image.open(io.BytesIO(client.get(body["url"]).content)).convert("RGB")
    assert img.getpixel((60, img.height - 60)) != (255, 0, 0)  # the background file itself stays logo-free


def test_concept_with_unknown_logo_is_400():
    r = client.post("/api/concept-image", json={"post_idea": "Warm tea", "logo": "../rules.json"})
    assert r.status_code == 400


# ---------- calendars ----------

ICS = """BEGIN:VCALENDAR
BEGIN:VEVENT
DTSTART;VALUE=DATE:20270910
DTEND;VALUE=DATE:20270913
SUMMARY:Riverfront Food\\, Music Fest
END:VEVENT
BEGIN:VEVENT
DTSTART:20270920T180000Z
SUMMARY:Weekly Night Market
RRULE:FREQ=WEEKLY
END:VEVENT
END:VCALENDAR
"""


def preview_file(name, data):
    return client.post("/api/calendar/preview", files={"file": (name, data)})


def test_ics_all_day_end_is_exclusive_and_repeats_warn():
    r = preview_file("city.ics", ICS.encode())
    assert r.status_code == 200, r.text
    first, second = r.json()["entries"]
    assert first["name"] == "Riverfront Food, Music Fest"
    assert (first["start"], first["end"]) == ("2027-09-10", "2027-09-12")
    assert first["type"] == "city_event" and second["start"] == "2027-09-20"
    assert "repeating" in r.json()["warnings"][0]


def test_csv_any_common_column_names():
    data = b"Title,Start Date,End Date\nFall Break,2027-10-11,2027-10-15\nLunar New Year,2/6/2027,\n,2027-01-01,\n"
    body = preview_file("x.csv", data).json()
    assert [e["type"] for e in body["entries"]] == ["school_break", "culture"]
    assert body["entries"][1]["start"] == "2027-02-06"
    assert "skipped" in body["warnings"][0]


def test_csv_without_needed_columns_explains():
    r = preview_file("x.csv", b"foo,bar\n1,2\n")
    assert r.status_code == 400 and "column" in r.json()["detail"]


def test_unknown_file_type_explains():
    assert preview_file("x.docx", b"hi").status_code == 400


def test_text_needs_the_model_and_says_so(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("WUSHILAND_MODEL", "test")
    r = client.post("/api/calendar/preview", data={"text": "Fall break is Oct 11"})
    assert r.status_code == 503


def test_model_extraction_keeps_only_valid_dates(monkeypatch):
    import llm
    monkeypatch.setattr(llm, "complete", lambda s, u: '{"entries": [{"name": "Fall Break", "start": "2027-10-11", '
                        '"end": "2027-10-15", "type": "school_break", "school": "pitt"}, '
                        '{"name": "Bad", "start": "sometime"}]}')
    body = client.post("/api/calendar/preview", data={"text": "calendar text"}).json()
    assert len(body["entries"]) == 1 and body["entries"][0]["school"] == "pitt"
    assert any("read by AI" in w for w in body["warnings"])


def save(entries, source="City 2027"):
    return client.post("/api/calendar/entries", json={"entries": entries, "source": source})


EVENT = {"name": "Riverfront Fest", "start": "2027-09-10", "end": "2027-09-12", "type": "city_event", "school": "both"}


def test_preview_saves_nothing_and_saving_reaches_context_cards():
    preview_file("city.ics", ICS.encode())
    assert get_day_context("2027-09-11")["events"] == []
    assert save([EVENT]).json()["added_days"] == 3
    card = get_day_context("2027-09-11")
    assert card["events"][0]["name"] == "Riverfront Fest"
    assert {"event_dip", "event_tie_in"} <= set(card["rules_triggered"])


def test_saving_twice_adds_nothing_and_a_year_can_be_removed():
    save([EVENT])
    assert save([EVENT]).json()["added_days"] == 0
    assert client.delete("/api/calendar/sources", params={"source": "City 2027"}).json()["removed_days"] == 3
    assert get_day_context("2027-09-11")["events"] == []
    assert client.delete("/api/calendar/sources", params={"source": "City 2027"}).status_code == 404


def test_school_periods_set_status_past_the_end_of_calendar_csv():
    assert get_day_context("2027-10-12")["mode"] == "no_data"
    save([{"name": "Fall Break", "start": "2027-10-11", "end": "2027-10-15", "type": "school_break", "school": "pitt"},
          {"name": "Fall Term", "start": "2027-10-11", "end": "2027-10-15", "type": "school_semester", "school": "cmu"}])
    card = get_day_context("2027-10-12")
    assert card["school_status"] == {"cmu": "semester", "pitt": "break"}
    assert card["mode"] == "partial_break" and card["events"] == []
    assert "offseason_gap" in card["rules_triggered"]


def test_culture_days_celebrate_instead_of_dipping():
    save([{"name": "Lantern Night", "start": "2027-02-06", "end": "2027-02-06", "type": "culture", "school": "both"}])
    card = get_day_context("2027-02-06")
    assert card["event_dip_flag"] is False and "community_culture" in card["rules_triggered"]


def test_impossible_dates_and_types_are_refused():
    assert save([{**EVENT, "end": "2027-01-01"}]).status_code == 400
    assert save([{**EVENT, "type": "nope"}]).status_code == 422


def test_tests_never_touch_the_real_events_file():
    real = Path(calendars.__file__).resolve().parent.parent / "data" / "events.csv"
    before = real.read_bytes()
    save([EVENT])
    assert real.read_bytes() == before


# ---------- guidelines ----------

def test_style_issues_do_not_fail_the_brand_check():
    style = brand_check("We are pleased to announce new tea!!!", rewrite=False)
    assert style["passed"] is True and style["issues"]
    assert brand_check("The healthiest tea", rewrite=False)["passed"] is False


def test_rule_level_can_change():
    r = client.put("/api/rules/event_dip", json={"description": "Edited.", "level": "must"})
    assert r.json()["level"] == "must"
    assert client.put("/api/rules/event_dip", json={"description": "x", "level": "sometimes"}).status_code == 422


def test_guides_can_be_edited():
    assert "Wushiland" in client.get("/api/guides/brand_guide").json()["text"]
    assert client.put("/api/guides/brand_guide", json={"text": "# New guide"}).status_code == 200
    assert client.get("/api/guides/brand_guide").json()["text"] == "# New guide"
    assert client.get("/api/guides/rules").status_code == 404


def test_every_asset_group_accepts_uploads():
    for kind in ("logos", "brand_kit", "photos", "past_ads"):
        assert upload("file.png", kind=kind).status_code == 201
    assert set(client.get("/api/assets").json()) == {"logos", "brand_kit", "photos", "past_ads"}
