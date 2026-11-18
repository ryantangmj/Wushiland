"""Brand check: deterministic rule-based checks first, then an optional LLM rewrite.

The rule-based part decides *what* is wrong. The LLM only rewrites wording.
"""

from __future__ import annotations

import os
import re

import llm
import skills
from context import DATA_DIR

# Style preferences: reported, but they don't fail the check. The client treats these as guidelines.
GUIDELINE_CHECKS = {"corporate_tone", "shouting"}

# (check id, message, regex patterns). Patterns are case-insensitive.
CHECKS: list[tuple[str, str, list[str]]] = [
    (
        "health_claim",
        "Health claim. The brand guide forbids health claims.",
        [r"\bhealth(y|ier|iest)\b", r"\bdetox", r"\bimmun", r"\bburns? fat\b", r"\bweight[- ]loss\b",
         r"\blose weight\b", r"\blow[- ]cal", r"\bguilt[- ]free\b", r"\bsuperfood\b", r"\bantioxidant",
         r"\bgood for you\b", r"\bboosts? (your )?(energy|metabolism|health)\b", r"\bcures?\b", r"\bnutritious\b"],
    ),
    (
        "competitor",
        "Competitor comparison or bashing. The brand guide forbids it.",
        [r"\bbetter than\b", r"\bworse than\b", r"\bunlike (the )?other", r"\bbeats? (the|any|every)\b",
         r"\bother (boba|tea) (shops?|places?)\b", r"\bdown the street\b", r"\bkung fu tea\b", r"\bgong ?cha\b",
         r"\bsharetea\b", r"\bchatime\b", r"\btiger sugar\b", r"\bcompetitor"],
    ),
    (
        "price_or_deal",
        "Price, discount or deal. Only offers on file may be used.",
        [r"\$\s?\d", r"\b\d+\s?% ?off\b", r"\bbogo\b", r"\bbuy one,? get one\b", r"\bdiscount",
         r"\bfor free\b", r"\bfree (drink|tea|topping|boba|cup)s?\b", r"\bhalf[- ]off\b", r"\bonly \$"],
    ),
    (
        "personal_data",
        "Possible customer personal data (email or phone number).",
        [r"[\w.+-]+@[\w-]+\.[\w.]+", r"\b\d{3}[-. ]\d{3}[-. ]\d{4}\b"],
    ),
    (
        "corporate_tone",
        "Corporate tone. The brand voice is friendly, not corporate.",
        [r"\bvalued customers?\b", r"\bsynerg", r"\bleverag", r"\bwe are pleased to\b", r"\besteemed\b",
         r"\bper our\b", r"\bat this time\b"],
    ),
    (
        "shouting",
        "Shouting (ALL CAPS or '!!!'). The brand voice is calm and friendly.",
        [r"!{3,}", r"\b[A-Z]{4,}\b(?:\W+\b[A-Z]{4,}\b)+"],
    ),
]


def rule_check(text: str) -> list[dict]:
    issues = []
    for check_id, message, patterns in CHECKS:
        flags = 0 if check_id == "shouting" else re.IGNORECASE
        matches = sorted({m.group(0) for p in patterns for m in re.finditer(p, text, flags)})
        if matches:
            level = "guideline" if check_id in GUIDELINE_CHECKS else "must"
            issues.append({"check": check_id, "message": message, "matches": matches, "level": level})
    return issues


def brand_check(text: str, rewrite: bool = True) -> dict:
    """Agent tool: check a draft against the brand guide, then suggest a fixed version.

    Code decides what is wrong (regex checks for health claims, competitor mentions, prices or deals, personal
    data, corporate tone and shouting). Only if a check fails and demo mode is off does the model rewrite the
    wording, using the brand-check skill's prompt.

    Args:
        text: the draft to check.
        rewrite: False skips the AI rewrite and returns the rule results only.

    Returns:
        {"text", "passed", "issues": [{"check", "message", "matches", "level": "must" | "guideline"}],
        "checked_against", "suggested_rewrite", "rewrite_source"}. passed is False only for "must" issues.
    """
    issues = rule_check(text)
    result: dict = {
        "text": text,
        "passed": not any(i["level"] == "must" for i in issues),
        "issues": issues,
        "checked_against": "data/brand_guide.md (DRAFT) + rule-based checks in brand.py",
        "suggested_rewrite": None,
        "rewrite_source": None,
    }
    if issues and rewrite and os.getenv("WUSHILAND_MOCK") != "1":
        guide = (DATA_DIR / "brand_guide.md").read_text(encoding="utf-8")
        issue_lines = "\n".join(f"- {i['check']}: {i['message']} (found: {', '.join(i['matches'])})" for i in issues)
        try:
            result["suggested_rewrite"] = llm.complete(
                skills.load("brand-check").instructions.format(brand_guide=guide),
                f"Draft:\n{text}\n\nIssues found by the rule-based check:\n{issue_lines}",
            )
            result["rewrite_source"] = "LLM rewrite"
        except llm.LLMError as e:
            result["rewrite_source"] = f"rewrite unavailable: {e}"
    return result
