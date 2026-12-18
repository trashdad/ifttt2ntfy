"""Dashboard sessions, bearer and CSRF checks."""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import re
import secrets
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping

MIN_TOKEN_LEN = 24
SESSION_TTL = 365 * 24 * 3600


@dataclass(frozen=True)
class Session:
    sid: str
    csrf: str
    expires: float


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class Sessions:
    """Sessions with optional disk storage and a shared bearer token."""

    def __init__(self, token: str, *, clock: Callable[[], float] = time.time,
                 store: Path | None = None):
        if len(token) < MIN_TOKEN_LEN:
            raise ValueError(f"token must be at least {MIN_TOKEN_LEN} characters")
        self._token = token
        self._clock = clock
        self._store = store
        self._lock = threading.Lock()
        self._sessions = self._load()

    def _load(self) -> dict[str, dict]:
        if self._store is None:
            return {}
        try:
            data = json.loads(self._store.read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError):
            return {}
        if not isinstance(data, dict) or data.get("token_hash") != _digest(self._token):
            return {}
        sessions = data.get("sessions")
        if not isinstance(sessions, dict):
            return {}
        now = self._clock()
        active = {}
        for key, entry in sessions.items():
            if not re.fullmatch(r"[0-9a-f]{64}", key) or not isinstance(entry, dict):
                continue
            csrf, expires = entry.get("csrf"), entry.get("expires")
            if not isinstance(csrf, str) or not csrf or not csrf.isascii():
                continue
            if type(expires) in (int, float) and now < expires < math.inf:
                active[key] = {"csrf": csrf, "expires": expires}
        return active

    def _save(self) -> None:
        """Write a private snapshot while holding the session lock."""
        if self._store is None:
            return
        tmp = self._store.with_name(self._store.name + ".tmp")
        try:
            self._store.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                os.fchmod(fd, 0o600)
                json.dump({"token_hash": _digest(self._token), "sessions": self._sessions}, f)
            os.replace(tmp, self._store)
        except OSError as exc:
            reason = " ".join(str(exc).splitlines())
            print(f"warning: could not save dashboard sessions: {reason}", file=sys.stderr)

    def check_token(self, candidate: str) -> bool:
        """Return True when candidate matches the dashboard token (constant-time compare)."""
        return hmac.compare_digest(candidate.encode("utf-8"), self._token.encode("utf-8"))

    def login(self, candidate: str) -> Session | None:
        """Create a new session when candidate matches the token; None otherwise."""
        if not self.check_token(candidate):
            return None
        sid = secrets.token_urlsafe(32)
        csrf = secrets.token_urlsafe(32)
        expires = self._clock() + SESSION_TTL
        sess = Session(sid=sid, csrf=csrf, expires=expires)
        with self._lock:
            self._sessions[_digest(sid)] = {"csrf": csrf, "expires": expires}
            self._save()
        return sess

    def get(self, sid: str) -> Session | None:
        """Return the session for sid, or None for unknown or expired; expired are forgotten."""
        with self._lock:
            key = _digest(sid)
            entry = self._sessions.get(key)
            if entry is None:
                return None
            if entry["expires"] <= self._clock():
                del self._sessions[key]
                self._save()
                return None
            return Session(sid=sid, **entry)

    def logout(self, sid: str) -> None:
        """Remove the session for sid."""
        with self._lock:
            self._sessions.pop(_digest(sid), None)
            self._save()


def bearer_ok(sessions: Sessions, headers: Mapping[str, str]) -> bool:
    """Return True when the authorization header contains a valid bearer token."""
    auth = headers.get("authorization")
    if not auth or not auth.startswith("Bearer "):
        return False
    token = auth[7:]
    return sessions.check_token(token)


def cookie_sid(headers: Mapping[str, str]) -> str:
    """Return the sid value from the cookie header, or empty string."""
    cookie_header = headers.get("cookie")
    if not cookie_header:
        return ""
    for part in cookie_header.split(";"):
        part = part.strip()
        if part.startswith("sid="):
            return part[4:]
    return ""


def csrf_ok(session: Session | None, supplied: str) -> bool:
    """Return True when the supplied CSRF token matches the session's CSRF token."""
    if session is None:
        return False
    return hmac.compare_digest(supplied.encode("utf-8"), session.csrf.encode("utf-8"))


def session_cookie(sid: str) -> str:
    """Return a Set-Cookie header value for the given session id."""
    return f"sid={sid}; HttpOnly; SameSite=Strict; Path=/; Max-Age={SESSION_TTL}"
