"""Turn a recorded weekly plan into a rating sheet (CSV) for Wushiland staff.

    python evaluation/make_rating_sheet.py evaluation/runs/<run>.json

Writes evaluation/ratings/sheet_<run>.csv with one row per item to rate: each day of the plan, each draft caption,
and the email and promo ideas. Open it in Excel or Google Sheets, give each rater a copy, and see
staff_rating_guide.md for how to score. Then run summarize_ratings.py on the filled-in copies.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

RATING_COLUMNS = ["voice_1to5", "accuracy_1to5", "usefulness_1to5", "would_post", "comments"]
COLUMNS = ["item", "kind", "day", "channel", "content", "why_rules", *RATING_COLUMNS]
_FIELD = re.compile(r"\*\*(Email idea|Promo idea):\*\*\s*(.+?)(?=\n\*\*|\Z)", re.S | re.I)
_BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s*")
_DRAFT_LABEL = re.compile(r"\*\*Draft copy[^:\n]*:\*\*:?", re.I)
_BOLD_HEADING = re.compile(r"^\s*\*\*[^*\n]+:\*\*", re.M)  # the next labelled field ends a Draft copy section
_NOT_A_CAPTION = re.compile(r"^\W*(why this works|why \(rules\)|why\b|hq approval|assumptions)", re.I)


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def plan_rows(answer: str) -> list[dict]:
    """Rows of the weekly table (Day | Channel | Post idea | Why (rules))."""
    rows = []
    for line in answer.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = _cells(line)
        if len(cells) < 3 or set("".join(cells)) <= set("-: ") or cells[0].lower() == "day":
            continue
        rows.append({"kind": "Plan day", "day": cells[0], "channel": cells[1], "content": cells[2],
                     "why_rules": cells[3] if len(cells) > 3 else ""})
    return rows


def caption_rows(answer: str) -> list[dict]:
    """Each caption under "Draft copy:", one per line. Lines that explain a caption (Why this works, Why (rules),
    HQ approval) are skipped, and bullets and numbering are removed."""
    rows = []
    for m in _DRAFT_LABEL.finditer(answer):
        rest = answer[m.end():]
        nxt = _BOLD_HEADING.search(rest)
        for line in rest[: nxt.start() if nxt else None].splitlines():
            text = _BULLET.sub("", line).strip().strip('"“”').strip()
            if len(text) <= 3 or _NOT_A_CAPTION.match(text):
                continue
            rows.append({"kind": "Caption", "day": "", "channel": "", "content": text, "why_rules": ""})
    return rows


def idea_rows(answer: str) -> list[dict]:
    return [{"kind": m.group(1).title(), "day": "", "channel": "", "content": " ".join(m.group(2).split()),
             "why_rules": ""} for m in _FIELD.finditer(answer)]


def build_sheet(answer: str) -> list[dict]:
    rows = plan_rows(answer) + caption_rows(answer) + idea_rows(answer)
    return [{"item": i, **r, **{c: "" for c in RATING_COLUMNS}} for i, r in enumerate(rows, 1)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run", type=Path, help="a .json file from record_live_run.py")
    args = parser.parse_args()

    run = json.loads(args.run.read_text(encoding="utf-8"))
    if not run.get("live"):
        print("Warning: this run is DEMO MODE output, not a live model run. Rate a live run for the evaluation.")
    rows = build_sheet(run["final_answer"])
    if not rows:
        raise SystemExit("No plan table or draft captions found in that run's answer. Record a weekly plan first.")
    out = args.run.parent.parent / "ratings" / f"sheet_{args.run.stem}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8-sig", newline="") as f:  # utf-8-sig so Excel reads it correctly
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} items to rate. Saved {out}")


if __name__ == "__main__":
    main()
