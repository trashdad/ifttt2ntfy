"""Secret detection — scan text for leaked values and tokens."""
from __future__ import annotations

import re
from typing import Mapping
from urllib.parse import urlsplit

TOKEN_RE = re.compile(r"tk_[A-Za-z0-9]{29}")

SAFE_VALUES: frozenset[str] = frozenset({
    "https://ntfy.example.com",
    "ntfy.example.com",
    "root@ntfy-host",
    "ntfy-host",
    "you@example.com",
    "127.0.0.1",
    "localhost",
    "http://127.0.0.1:7777",
})

_URL_KEYS = ("NTFY_BASE_URL", "DASHBOARD_URL", "NTFY_HOST_ADMIN_URL")
_OTHER_KEYS = ("NTFY_SSH_TARGET", "ALERT_EMAIL", "DASHBOARD_TOKEN", "DASHBOARD_BIND")


def blocked_values(env: Mapping[str, str]) -> dict[str, str]:
    """Return a mapping of label → value for all secret values to watch for."""
    result: dict[str, str] = {}

    def _add(label: str, value: str) -> None:
        if not value or len(value) < 4 or value in SAFE_VALUES:
            return
        result[label] = value

    for key in _URL_KEYS:
        value = env.get(key, "")
        if not value:
            continue
        _add(key, value)
        try:
            hostname = urlsplit(value).hostname
            if hostname:
                _add(f"{key} host", hostname)
        except ValueError:
            pass

    for key in ("NTFY_SSH_TARGET", "ALERT_EMAIL", "DASHBOARD_TOKEN", "DASHBOARD_BIND"):
        value = env.get(key, "")
        if not value:
            continue
        _add(key, value)
        if key == "NTFY_SSH_TARGET" and "@" in value:
            _add(f"{key} host", value.split("@", 1)[1])

    extra = env.get("SECRET_SCAN_EXTRA", "")
    if extra:
        for i, item in enumerate(extra.split(",")):
            _add(f"SECRET_SCAN_EXTRA[{i}]", item.strip())

    return result


def find_leaks(text: str, blocked: Mapping[str, str]) -> list[str]:
    """Return a list of labels for detected secrets. Never returns the values themselves."""
    leaks: list[str] = []

    if TOKEN_RE.search(text):
        leaks.append("ntfy token")

    text_lower = text.lower()
    for label, value in blocked.items():
        if value.lower() in text_lower:
            leaks.append(label)

    return leaks