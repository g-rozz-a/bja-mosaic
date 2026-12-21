"""Tidy Mosaics as a desktop app: python -m bja_mosaic.desktop

Runs the same app as the web version, but only for this computer, inside its own
window (WebKit on a Mac, through pywebview) instead of a browser tab:

- The server listens on 127.0.0.1 only, on a free port picked at launch, so nothing
  on the network can reach it.
- There is no access code. Each launch makes a new random secret, and only the app's
  own window knows it; it uses it once to sign in.
- Patterns are kept in the usual place for app data (on a Mac:
  ~/Library/Application Support/Tidy Mosaics).
"""

from __future__ import annotations

import os
import secrets
import socket
import sys
import threading
import time
from pathlib import Path

import uvicorn

from .web.app import create_app

APP_NAME = "Tidy Mosaics"


def data_folder() -> Path:
    """Where the app keeps patterns on this kind of computer."""
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / APP_NAME


def start_server(data: Path, token: str) -> tuple[uvicorn.Server, int]:
    """Start the app on a free local port in a background thread; return once it answers."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    app = create_app(data, desktop_token=token)
    config = uvicorn.Config(app, server_header=False, proxy_headers=False, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 20
    while not server.started:
        if not thread.is_alive() or time.monotonic() > deadline:
            raise RuntimeError("the app's built-in server didn't start")
        time.sleep(0.05)
    return server, port


def self_test() -> int:
    """Start the built-in server, sign in and list patterns, without opening a window.

    Used by the build to check that the frozen app really works.
    """
    import tempfile
    import urllib.request
    from http.cookiejar import CookieJar

    with tempfile.TemporaryDirectory() as tmp:
        token = secrets.token_urlsafe(32)
        server, port = start_server(Path(tmp), token)
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                                 urllib.request.HTTPCookieProcessor(CookieJar()))
            base = f"http://127.0.0.1:{port}"
            page = opener.open(f"{base}/desktop-login?token={token}", timeout=10).read().decode()
            assert "Tidy Mosaics" in page, "home page didn't load"
            req = urllib.request.Request(f"{base}/api/projects", headers={"X-Mosaic": "1"})
            assert opener.open(req, timeout=10).read() == b"[]", "pattern list didn't load"
            css = opener.open(f"{base}/static/style.css", timeout=10).read()
            assert len(css) > 1000, "style sheet missing"
        finally:
            server.should_exit = True
    print("self-test OK")
    return 0


def main() -> None:
    if "--self-test" in sys.argv[1:]:
        sys.exit(self_test())
    import webview  # pywebview; only needed for the desktop app

    data = data_folder()
    data.mkdir(parents=True, exist_ok=True)
    token = secrets.token_urlsafe(32)
    server, port = start_server(data, token)

    webview.settings["ALLOW_DOWNLOADS"] = True  # "Save as PDF" and similar go to Downloads
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
    webview.create_window(
        APP_NAME, f"http://127.0.0.1:{port}/desktop-login?token={token}",
        width=1320, height=900, min_size=(900, 640), text_select=True, zoomable=True,
    )
    try:
        webview.start(private_mode=True)  # nothing kept by the web view between launches
    finally:
        server.should_exit = True


if __name__ == "__main__":
    main()
