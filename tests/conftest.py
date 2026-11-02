import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import context  # noqa: E402


@pytest.fixture(autouse=True)
def _private_rules_file(tmp_path, monkeypatch):
    """Tests read and write a copy of rules.json, never the real file."""
    copy = tmp_path / "rules.json"
    shutil.copy(context.RULES_PATH, copy)
    monkeypatch.setattr(context, "RULES_PATH", copy)
    context.load_rules.cache_clear()
    yield
    context.load_rules.cache_clear()
