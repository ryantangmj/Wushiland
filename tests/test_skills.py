"""Every skill folder follows the SKILL.md + scripts/ + references/ layout, and its prompts load."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import pytest  # noqa: E402

import paths  # noqa: E402
import skills  # noqa: E402

EXPECTED = ["brand-check", "concept-image", "content-planner"]


def test_every_skill_folder_has_a_skill_md():
    folders = sorted(p.name for p in paths.SKILLS_DIR.iterdir() if p.is_dir())
    assert folders == skills.names() == EXPECTED


@pytest.mark.parametrize("name", EXPECTED)
def test_skill_frontmatter_and_layout(name):
    skill = skills.load(name)
    assert skill.name == name and skill.description and skill.instructions.strip()
    assert not skill.instructions.startswith("---")
    allowed = {"SKILL.md", "scripts", "references", "assets"}
    assert {p.name for p in skill.dir.iterdir() if p.name != "__pycache__"} <= allowed
    for data_file in filter(None, (f.strip() for f in skill.meta.get("data", "").split(","))):
        assert (paths.APP_ROOT / data_file).exists(), f"{name} names a missing data file: {data_file}"


@pytest.mark.parametrize("name", ["content-planner", "brand-check"])
def test_template_fields_are_the_only_format_fields(name):
    skill = skills.load(name)
    fields = [f.strip() for f in skill.meta["template_fields"].split(",")]
    skill.instructions.format(**{f: "x" for f in fields})  # raises KeyError if SKILL.md has an unlisted field


def test_planner_references_load():
    import agent

    assert all(m["role"] in ("user", "assistant") for m in agent.FEW_SHOT)
    assert json.loads(agent.SKILL.reference("few-shot.json")) == agent.FEW_SHOT
    assert {"fallback", "week-nov16", "brand-check-rewrite"} <= set(agent.MOCK_ANSWERS)


def test_skill_md_without_frontmatter_is_rejected(tmp_path, monkeypatch):
    (tmp_path / "broken").mkdir()
    (tmp_path / "broken" / "SKILL.md").write_text("no frontmatter here")
    monkeypatch.setattr(paths, "SKILLS_DIR", tmp_path)
    skills.load.cache_clear()
    try:
        with pytest.raises(ValueError, match="frontmatter"):
            skills.load("broken")
    finally:
        skills.load.cache_clear()
