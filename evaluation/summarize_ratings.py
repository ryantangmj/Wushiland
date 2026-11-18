"""Summarize the staff ratings of a sample week.

    python evaluation/summarize_ratings.py evaluation/ratings/sheet_<run>_alice.csv evaluation/ratings/sheet_<run>_bob.csv

Each file is one rater's filled-in copy of a sheet from make_rating_sheet.py. Writes ratings_summary_<time>.md next
to the first file, with the averages per criterion and per kind of item, how many items staff would post, and
every comment.
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import mean

SCORES = {"voice_1to5": "Brand voice", "accuracy_1to5": "Facts correct", "usefulness_1to5": "Useful"}
WOULD_POST = ("as-is", "with edits", "no")


def read_ratings(files: list[Path]) -> tuple[list[dict], list[str]]:
    """Rated rows from every file, plus problems found (bad scores are left out, not guessed)."""
    rows, problems = [], []
    for f in files:
        with open(f, encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh):
                r["rater"] = f.stem
                for col in SCORES:
                    value = (r.get(col) or "").strip()
                    if value and not (value.isdigit() and 1 <= int(value) <= 5):
                        problems.append(f"{f.name} item {r['item']}: {col} '{value}' is not 1 to 5; left out")
                        r[col] = ""
                post = (r.get("would_post") or "").strip().lower()
                if post and post not in WOULD_POST:
                    problems.append(f"{f.name} item {r['item']}: would_post '{post}' is not one of {', '.join(WOULD_POST)}")
                    post = ""
                r["would_post"] = post
                if any((r.get(c) or "").strip() for c in SCORES) or post:
                    rows.append(r)
    return rows, problems


def _avg(rows: list[dict], col: str) -> str:
    values = [int(r[col]) for r in rows if (r.get(col) or "").strip()]
    return f"{mean(values):.1f} (n={len(values)})" if values else "–"


def summarize(rows: list[dict], problems: list[str], files: list[Path]) -> str:
    raters = sorted({r["rater"] for r in rows})
    out = ["# Staff ratings of a sample week", "",
           f"- Raters: {len(raters)} ({', '.join(raters)}) · rated items: {len(rows)} · "
           f"summarized {datetime.now():%Y-%m-%d}", f"- Sheets: {', '.join(f.name for f in files)}", "",
           "## Average score (1 = poor, 5 = excellent)", "", "| Item | " + " | ".join(SCORES.values()) + " |",
           "|---|" + "---|" * len(SCORES)]
    out.append("| **All items** | " + " | ".join(_avg(rows, c) for c in SCORES) + " |")
    for kind in sorted({r["kind"] for r in rows}):
        mine = [r for r in rows if r["kind"] == kind]
        out.append(f"| {kind} | " + " | ".join(_avg(mine, c) for c in SCORES) + " |")
    posts = Counter(r["would_post"] for r in rows if r["would_post"])
    total = sum(posts.values())
    out += ["", "## Would staff post it?", ""]
    out += [f"- {k}: {posts[k]} of {total} ({posts[k] / total:.0%})" for k in WOULD_POST] if total else ["- not rated"]
    comments = [r for r in rows if (r.get("comments") or "").strip()]
    out += ["", "## Comments", ""]
    out += [f"- **{r['rater']}**, item {r['item']} ({r['kind']}{', ' + r['day'] if r.get('day') else ''}): "
            f"{r['comments'].strip()}" for r in comments] or ["- none"]
    if problems:
        out += ["", "## Entries left out", ""] + [f"- {p}" for p in problems]
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sheets", nargs="+", type=Path)
    args = parser.parse_args()
    rows, problems = read_ratings(args.sheets)
    if not rows:
        raise SystemExit("No ratings found. Fill in the score columns first.")
    out = args.sheets[0].parent / f"ratings_summary_{datetime.now():%Y%m%d-%H%M%S}.md"
    out.write_text(summarize(rows, problems, args.sheets), encoding="utf-8")
    print(f"{len(rows)} rated items. Saved {out}")


if __name__ == "__main__":
    main()
