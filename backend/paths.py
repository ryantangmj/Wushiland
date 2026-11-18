"""Where the app's files live.

In the packaged app, data sits in plain folders so staff can back it up and updates can keep it: next to the .exe on
Windows, and in a home folder on Mac, because macOS may run a downloaded app from a hidden read-only location.
"""

from __future__ import annotations

import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))
MAC_APP = FROZEN and sys.platform == "darwin"

if MAC_APP:
    APP_ROOT = Path.home() / "Wushiland Planner"
elif FROZEN:
    APP_ROOT = Path(sys.executable).resolve().parent
else:
    APP_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = APP_ROOT / "data"
OUTPUT_DIR = APP_ROOT / "outputs" / "concepts"
DB_PATH = APP_ROOT / "planner.db"  # accounts and chats; outside data/ so a build never ships anyone's account
ENV_PATH = APP_ROOT / ".env" if FROZEN else APP_ROOT / "backend" / ".env"
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", APP_ROOT))
WEB_DIR = BUNDLE_DIR / "web" if FROZEN else APP_ROOT / "frontend" / "dist"
STARTER_DIR = BUNDLE_DIR / "starter_data"  # Mac only: copied to DATA_DIR on first run
SKILLS_DIR = BUNDLE_DIR / "skills" if FROZEN else APP_ROOT / "skills"  # read-only: ships with the app, not with data

# Each skill's scripts/ holds modules imported by name (import agent, brand, concept), so put them on the path.
for _scripts in sorted(SKILLS_DIR.glob("*/scripts")):
    if str(_scripts) not in sys.path:
        sys.path.append(str(_scripts))
