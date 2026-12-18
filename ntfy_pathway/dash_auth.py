"""Dashboard sessions, bearer and CSRF checks."""
from __future__ import annotations

import hmac
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Callable, Mapping

MIN_TOKEN_LEN = 24
SESSION_TTL = 43200  # 12 hours


@dataclass(frozen=True)
class Session:
    sid: str
    csrf: str
    expires: float


class Sessions:
    """In-memory session store with a shared bearer token."""

    def __init__(self, token: str, *, clock: Callable[[], float] = time.time):
        if len(token) < MIN_TOKEN_LEN:
            raise ValueError(f"token must be at least {MIN_TOKEN_LEN} characters")
        self._token = token
        self._clock = clock
        self._sessions: dict[str, Session] = {}
        self._lock = threading.Lock()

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
            self._sessions[sid] = sess
        return sess

    def get(self, sid: str) -> Session | None:
        """Return the session for sid, or None for unknown or expired; expired are forgotten."""
        with self._lock:
            sess = self._sessions.get(sid)
            if sess is None:
                return None
            if sess.expires < self._clock():
                del self._sessions[sid]
                return None
            return sess

    def logout(self, sid: str) -> None:
        """Remove the session for sid."""
        with self._lock:
            self._sessions.pop(sid, None)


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
