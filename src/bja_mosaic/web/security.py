"""Access code, sessions, login rate limiting, and request checks.

The app is meant for one household. It sits behind a single access code;
a successful login gets a random session cookie (HttpOnly, SameSite=Strict).
"""

from __future__ import annotations

import hmac
import os
import secrets
import stat
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

CODE_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # no look-alikes (0/o, 1/l/i)
SESSION_COOKIE = "mosaic_session"


def generate_code() -> str:
    groups = ["".join(secrets.choice(CODE_ALPHABET) for _ in range(4)) for _ in range(3)]
    return "-".join(groups)


def load_or_create_code(data_dir: Path) -> str:
    """Read the access code from the data folder, creating one on first run.

    The file is readable only by the current user where the OS supports it.
    The ``MOSAIC_ACCESS_CODE`` environment variable overrides the file.
    """
    env = os.environ.get("MOSAIC_ACCESS_CODE", "").strip()
    if env:
        if len(env) < 8:
            raise ValueError("MOSAIC_ACCESS_CODE must be at least 8 characters")
        return env
    path = data_dir / "access-code.txt"
    if path.exists():
        code = path.read_text(encoding="utf-8").strip()
        if len(code) >= 8:
            return code
    code = generate_code()
    data_dir.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, stat.S_IRUSR | stat.S_IWUSR)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(code + "\n")
    return code


def normalise(code: str) -> str:
    return code.strip().lower().replace(" ", "")


class Sessions:
    def __init__(self, lifetime_seconds: int) -> None:
        self._lifetime = lifetime_seconds
        self._sessions: dict[str, float] = {}
        self._lock = threading.Lock()

    def create(self) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._sessions[token] = time.time() + self._lifetime
        return token

    def valid(self, token: str | None) -> bool:
        if not token:
            return False
        with self._lock:
            expiry = self._sessions.get(token)
            if expiry is None:
                return False
            if expiry < time.time():
                del self._sessions[token]
                return False
            return True

    def end(self, token: str | None) -> None:
        if token:
            with self._lock:
                self._sessions.pop(token, None)


class LoginLimiter:
    """At most ``max_failures`` wrong codes per client in ``window`` seconds."""

    def __init__(self, max_failures: int = 8, window: int = 15 * 60) -> None:
        self.max_failures = max_failures
        self.window = window
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _trim(self, q: deque[float], now: float) -> None:
        while q and q[0] < now - self.window:
            q.popleft()

    def blocked(self, client: str) -> bool:
        now = time.time()
        with self._lock:
            q = self._failures[client]
            self._trim(q, now)
            return len(q) >= self.max_failures

    def fail(self, client: str) -> None:
        with self._lock:
            self._failures[client].append(time.time())

    def reset(self, client: str) -> None:
        with self._lock:
            self._failures.pop(client, None)


def code_matches(given: str, expected: str) -> bool:
    return hmac.compare_digest(normalise(given).encode(), normalise(expected).encode())


SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self'; script-src 'self'; "
        "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",  # "no-referrer" makes browsers send Origin: null on form posts
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cache-Control": "no-store",
}
