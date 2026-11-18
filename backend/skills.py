"""Load the skills in skills/: each folder is one LLM capability.

    skills/<name>/
    ├── SKILL.md      frontmatter (name, description, ...) + the instructions sent to the model
    ├── scripts/      Python for the skill (importable by module name; paths.py puts it on sys.path)
    └── references/   extra prompt text and examples, loaded only when needed

Staff-editable files (rules, guides, logos) stay in data/, so a skill's frontmatter only names the ones it reads.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import paths


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    instructions: str  # SKILL.md body: the text sent to the model
    meta: dict[str, str] = field(default_factory=dict)  # every frontmatter field

    @property
    def dir(self) -> Path:
        return paths.SKILLS_DIR / self.name

    def reference(self, file: str) -> str:
        return (self.dir / "references" / file).read_text(encoding="utf-8")

    def references(self, folder: str) -> dict[str, str]:
        """Every .md file in references/<folder>, keyed by file name without .md."""
        return {p.stem: p.read_text(encoding="utf-8") for p in sorted((self.dir / "references" / folder).glob("*.md"))}


def _split_frontmatter(text: str, source: Path) -> tuple[dict[str, str], str]:
    if not text.startswith("---\n"):
        raise ValueError(f"{source} must start with a '---' frontmatter block")
    head, sep, body = text[4:].partition("\n---\n")
    if not sep:
        raise ValueError(f"{source} has no closing '---' after its frontmatter")
    meta = {}
    for line in head.splitlines():
        if line.strip():
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
    return meta, body.lstrip("\n")


@lru_cache(maxsize=None)
def load(name: str) -> Skill:
    source = paths.SKILLS_DIR / name / "SKILL.md"
    meta, body = _split_frontmatter(source.read_text(encoding="utf-8"), source)
    if meta.get("name") != name:
        raise ValueError(f"{source}: frontmatter name '{meta.get('name')}' does not match its folder '{name}'")
    if not meta.get("description"):
        raise ValueError(f"{source}: frontmatter needs a description")
    return Skill(name=name, description=meta["description"], instructions=body, meta=meta)


def names() -> list[str]:
    return sorted(p.parent.name for p in paths.SKILLS_DIR.glob("*/SKILL.md"))
