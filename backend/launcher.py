"""Entry point of the packaged app: start the server on this computer and open the browser."""

from __future__ import annotations

import json
import os
import shutil
import socket
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
import webbrowser

import paths

HOST = "127.0.0.1"  # this computer only, never the network
PORT = 8765


def _is_planner(url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/api/health", timeout=1) as r:
            return "mock_mode" in json.load(r)
    except (OSError, ValueError):
        return False


def _port_free(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex((HOST, port)) != 0


def _free_port() -> int:
    with socket.socket() as s:
        s.bind((HOST, 0))
        return s.getsockname()[1]


def _open_when_ready(url: str) -> None:
    for _ in range(120):
        if _is_planner(url):
            print(f"Wushiland Planner is running at {url}")
            print("Leave this window open while you work. Close it to stop the planner.")
            if os.getenv("WUSHILAND_NO_BROWSER") != "1":
                webbrowser.open(url)
            return
        time.sleep(0.5)
    print("The planner took too long to start.")


def seed_data() -> None:
    """First run on Mac: copy the starter files out of the app. Existing data is never touched."""
    if paths.STARTER_DIR.is_dir() and not paths.DATA_DIR.exists():
        shutil.copytree(paths.STARTER_DIR, paths.DATA_DIR)


def main() -> None:
    url = f"http://localhost:{PORT}"
    if _is_planner(url):  # started twice: just show the one that is running
        print("Wushiland Planner is already running.")
        if os.getenv("WUSHILAND_NO_BROWSER") != "1":
            webbrowser.open(url)
        return
    seed_data()
    port = PORT if _port_free(PORT) else _free_port()
    url = f"http://localhost:{port}"

    print("Starting Wushiland Planner...")
    import uvicorn

    from main import app

    threading.Thread(target=_open_when_ready, args=(url,), daemon=True).start()
    uvicorn.run(app, host=HOST, port=port, log_level="warning")


if __name__ == "__main__":
    if paths.MAC_APP:  # a Mac app has no console window, so its messages go to a file
        paths.APP_ROOT.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(paths.APP_ROOT / "planner.log", "a", buffering=1, encoding="utf-8")
    try:
        main()
    except Exception:
        traceback.print_exc()
        if not paths.MAC_APP:
            input("\nThe planner could not start. Press Enter to close this window.")
        sys.exit(1)
