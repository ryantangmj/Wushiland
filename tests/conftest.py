import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

# Tests never touch the real planner.db: one throwaway database for the whole run, set before anything opens one.
os.environ["WUSHILAND_DATABASE_URL"] = f"sqlite:///{Path(tempfile.mkdtemp()) / 'test.db'}"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import context  # noqa: E402


@pytest.fixture(autouse=True)
def _private_rules_file(tmp_path, monkeypatch):
    """Tests read and write copies of the editable data files, never the real ones."""
    copy = tmp_path / "rules.json"
    shutil.copy(context.RULES_PATH, copy)
    monkeypatch.setattr(context, "RULES_PATH", copy)
    events = tmp_path / "events.csv"
    shutil.copy(context.EVENTS_PATH, events)
    monkeypatch.setattr(context, "EVENTS_PATH", events)
    guide = tmp_path / "brand_guide.md"
    shutil.copy(context.GUIDE_PATHS["brand_guide"], guide)
    monkeypatch.setitem(context.GUIDE_PATHS, "brand_guide", guide)
    import concept
    fonts = tmp_path / "fonts.json"
    shutil.copy(concept.FONTS_PATH, fonts)
    monkeypatch.setattr(concept, "FONTS_PATH", fonts)
    context.load_rules.cache_clear()
    context._events.cache_clear()
    yield
    context.load_rules.cache_clear()
    context._events.cache_clear()
