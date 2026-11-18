"""Start the built app with no key and check the things that only break once packaged. Run after build.py."""

from __future__ import annotations

import http.cookiejar
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

DIST = Path(__file__).resolve().parent.parent / "dist"
MAC = sys.platform == "darwin"
URL = "http://localhost:8765"
BROWSER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))  # keeps the sign-in


def fetch(path: str, body: dict | None = None) -> bytes:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(URL + path, data, {"Content-Type": "application/json"})
    with BROWSER.open(req, timeout=30) as r:
        return r.read()


def call(path: str, body: dict | None = None) -> dict:
    return json.loads(fetch(path, body))


def main() -> None:
    home = Path(tempfile.mkdtemp())
    exe = DIST / "Wushiland Planner.app/Contents/MacOS/Wushiland Planner" if MAC else DIST / "Wushiland Planner/Wushiland Planner.exe"
    env = {**os.environ, "HOME": str(home), "WUSHILAND_NO_BROWSER": "1", "WUSHILAND_MOCK": "1"}
    app = subprocess.Popen([str(exe)], env=env)
    try:
        for _ in range(120):
            try:
                health = call("/api/health")
                break
            except OSError:
                time.sleep(1)
        else:
            raise SystemExit("The app did not start.")
        assert health["can_quit"] is True, health

        with urllib.request.urlopen(URL + "/", timeout=30) as r:
            assert b"root" in r.read(), "the page did not load"
        assert call("/api/auth/status")["needs_setup"] is True, "a fresh install must start with no accounts"
        assert call("/api/auth/setup", {"username": "smoke", "password": "smoke-test-1"})["user"]["is_admin"]
        assert call("/api/offers")["today"], "time zones failed"
        assert len(call("/api/rules")["rules"]) >= 16, "starter data missing"
        assert call("/api/assets")["logos"], "logos missing"

        made = call("/api/concept-image", {"post_idea": "Warm tea", "logo": "wordmark_black.png"})
        assert any(t["tool"] == "logo_overlay" for t in made["trace"]), made["trace"]
        assert fetch(made["url"]).startswith(b"\x89PNG"), "no image"

        root = home / "Wushiland Planner" if MAC else exe.parent
        assert list((root / "outputs/concepts").glob("*.png")), f"no saved image in {root}"
        assert (root / "data/rules.json").is_file(), f"no data in {root}"
        assert (root / "planner.db").is_file(), f"no database in {root}"

        call("/api/quit", {"confirm": True})
        app.wait(timeout=15)
        print("Smoke test passed.")
    finally:
        if app.poll() is None:
            app.kill()


if __name__ == "__main__":
    main()
