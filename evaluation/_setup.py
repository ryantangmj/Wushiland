"""Shared setup for the evaluation scripts: import the app's code and settings, and label live vs demo output."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = ROOT / "evaluation"
sys.path.insert(0, str(ROOT / "backend"))

import paths  # noqa: E402  (also puts skills/*/scripts on the path)
from dotenv import load_dotenv  # noqa: E402

import agent  # noqa: E402
import llm  # noqa: E402
from context import today  # noqa: E402

LIVE_LABEL = "LIVE MODEL RUN"
DEMO_LABEL = "DEMO MODE (canned answer, no model call)"


def load_settings() -> None:
    """Load the key and model saved in the app (backend/.env); real environment variables win. Scripts call this
    in main(), not on import, so tests never pick up a real key."""
    load_dotenv(paths.ENV_PATH)


def require_live() -> str:
    """Stop unless a real model call is possible. Returns the model name."""
    if agent.mock_mode():
        raise SystemExit("Demo mode is on (WUSHILAND_MOCK=1). Set WUSHILAND_MOCK=0 for a live run.")
    if not os.getenv("OPENAI_API_KEY") or not llm.model_name():
        raise SystemExit("No OpenAI key or chat model. Save them in the app (AI settings) or in backend/.env.")
    return llm.model_name() or ""


def run_info(live: bool) -> dict:
    """Who, what and when, so a reader can tell a real model run from demo output."""
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                                text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True,
                               text=True, check=True).stdout.strip()
        commit += " + uncommitted changes" if dirty else ""
    except (OSError, subprocess.CalledProcessError):
        commit = "unknown"
    return {
        "label": LIVE_LABEL if live else DEMO_LABEL,
        "live": live,
        "model": llm.model_name() if live else None,
        "recorded_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "app_today": today().isoformat(),
        "git_commit": commit,
    }


def stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def slug(text: str, n: int = 40) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:n].strip("-") or "run"


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


def short(value: object, n: int = 600) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    return text if len(text) <= n else text[:n] + f" … ({len(text) - n} more characters in the .json file)"
