"""The concept image editor: saving moved and restyled text and logo layers."""

import io
import os
import sys
from pathlib import Path

os.environ["WUSHILAND_MOCK"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import pytest  # noqa: E402
from PIL import Image  # noqa: E402

import assets  # noqa: E402
import paths  # noqa: E402
from main import app  # noqa: E402,F401
from support import signed_in_client  # noqa: E402

client = signed_in_client()


@pytest.fixture(autouse=True)
def _tmp_files(tmp_path, monkeypatch):
    monkeypatch.setattr(assets, "ASSETS_DIR", tmp_path / "assets")
    monkeypatch.setattr(paths, "OUTPUT_DIR", tmp_path / "out")
    monkeypatch.setenv("WUSHILAND_TODAY", "2026-11-02")


def make(**body) -> dict:
    r = client.post("/api/concept-image", json={
        "post_idea": "Warm matcha latte", "text_blocks": [{"label": "Headline", "text": "Warm up with us"}],
        "offer_text": "Buy one get one", "offer_start": "2026-11-03", **body})
    assert r.status_code == 200, r.text
    return r.json()


def save(image: dict, layers: list[dict], c=client):
    return c.put(f"/api/images/{image['id']}/layers", json={"layers": layers})


def test_edits_are_saved_and_come_back_with_the_image():
    image = make()
    layers = image["layers"]
    headline = next(l for l in layers if l["label"] == "Headline")
    headline.update(text="Cozy up with us", size=0.1, color="#E3C000", caps=False, w=0.5, x=0.3, font="Palatino")
    offer = next(l for l in layers if l["label"] == "Offer line")
    offer.update(y=0.5, color="#FFFFFF")  # locked lines can still be moved and restyled
    layers.append({"id": "t9", "kind": "text", "label": "Body", "text": "Tea first, every cup", "x": 0.1, "y": 0.7,
                   "w": 0.8, "size": 0.03, "color": "#1F1F1F", "font": "Georgia"})
    r = save(image, layers)
    assert r.status_code == 200, r.text
    saved = {l["label"]: l for l in r.json()["layers"]}
    assert saved["Headline"]["text"] == "Cozy up with us" and saved["Headline"]["font"] == "Palatino"
    assert saved["Offer line"]["y"] == 0.5 and saved["Body"]["text"] == "Tea first, every cup"
    import history  # what the chat sends back when the image is shown again
    stored = {l["label"]: l for l in history.image_details(_owner(image), image["id"])["layers"]}
    assert stored["Headline"]["text"] == "Cozy up with us"


def _owner(image: dict) -> str:
    import db
    with db.session() as s:
        return s.get(db.ConceptImage, image["id"]).user_id


def test_free_lines_get_the_same_checks_as_when_the_image_was_made():
    image = make()
    for bad in ("Only $5 today", "Buy one get one free", "Back on Nov 16", "Healthy and detox"):
        layers = [dict(l) for l in image["layers"]]
        layers[0]["text"] = bad
        r = save(image, layers)
        assert r.status_code == 400, bad


def test_offer_lines_cannot_be_reworded_unlocked_or_removed():
    image = make()
    reworded = [dict(l) for l in image["layers"]]
    next(l for l in reworded if l["label"] == "Offer line")["text"] = "Buy one get two"
    assert save(image, reworded).status_code == 400
    removed = [l for l in image["layers"] if l["label"] != "Dates"]
    assert save(image, removed).status_code == 400
    unlocked = [dict(l) for l in image["layers"]]
    next(l for l in unlocked if l["label"] == "Dates")["locked"] = False
    assert save(image, unlocked).status_code == 400


def test_fonts_colors_logos_and_limits_are_checked():
    image = make()

    def with_change(**change):
        layers = [dict(l) for l in image["layers"]]
        layers[0].update(change)
        return save(image, layers)

    assert with_change(font="Comic Sans MS").status_code == 400
    assert with_change(font="Arial").status_code == 400  # override font, but HQ has not allowed overrides
    assert with_change(color="red").status_code == 400
    assert with_change(x=1.5).status_code == 422
    assert with_change(size=0).status_code == 422
    logo = {"id": "logo", "kind": "logo", "name": "../rules.json", "x": 0.1, "y": 0.1, "w": 0.2}
    assert save(image, image["layers"] + [logo]).status_code == 400
    many = [{"id": f"b{i}", "kind": "text", "label": "Body", "text": f"line {i}", "x": 0.1, "y": 0.1, "w": 0.5,
             "size": 0.03, "color": "#000000", "font": "Georgia"} for i in range(5)]
    assert save(image, image["layers"] + many).status_code == 400  # 6 free lines


def test_hq_override_allows_the_wider_font_list():
    image = make()
    assert client.put("/api/fonts", json={"allow_override": True}).json()["allow_override"] is True
    layers = [dict(l) for l in image["layers"]]
    layers[0]["font"] = "Arial"
    assert save(image, layers).status_code == 200
    staff = signed_in_client("layerstaff", "staff-password-1", is_admin=False)
    assert staff.put("/api/fonts", json={"allow_override": False}).status_code == 403
    assert staff.get("/api/fonts").json()["allowed"]


def test_only_the_owner_can_edit_and_old_images_are_not_editable():
    image = make()
    other = signed_in_client("layerother", "staff-password-1", is_admin=False)
    assert save(image, image["layers"], c=other).status_code == 404
    assert client.put("/api/images/nope/layers", json={"layers": []}).status_code == 404

    import db
    import history
    with db.session() as s:
        row = s.get(db.ConceptImage, image["id"])
        row.details = {k: v for k, v in row.details.items() if k != "layers"}
        s.commit()
    old = history.image_dict(db.session().get(db.ConceptImage, image["id"]))
    assert old["editable"] is False and old["layers"] == []
    assert save(image, []).status_code == 400


def test_the_background_file_has_no_words_or_logo():
    assets.ASSETS_DIR.joinpath("logos").mkdir(parents=True)
    buf = io.BytesIO()
    Image.new("RGBA", (400, 100), (255, 0, 0, 255)).save(buf, "PNG")
    assets.ASSETS_DIR.joinpath("logos", "red.png").write_bytes(buf.getvalue())
    image = make(logo="red.png", logo_position="top_left")
    bg = Image.open(io.BytesIO(client.get(image["url"]).content)).convert("RGB")
    assert bg.getpixel((60, 60)) != (255, 0, 0)
    assert any(l["kind"] == "logo" for l in image["layers"])


def test_an_older_install_without_fonts_json_still_works(tmp_path, monkeypatch):
    import concept
    monkeypatch.setattr(concept, "FONTS_PATH", tmp_path / "missing" / "fonts.json")
    image = make()  # concept generation reads the default font
    assert image["layers"][0]["font"] == concept.DEFAULT_FONTS["default"]
    assert client.get("/api/fonts").json()["allowed"] == concept.DEFAULT_FONTS["allowed"]
    assert save(image, image["layers"]).status_code == 200
    concept.FONTS_PATH.parent.mkdir()
    assert client.put("/api/fonts", json={"allow_override": True}).json()["allow_override"] is True  # creates the file
