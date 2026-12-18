"""Local pathway state: applet IDs and on/off flags in a git-ignored JSON file."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Mapping

DEFAULT_ENTRY: dict[str, object] = {
    "applet_id": "",
    "applet_url": "",
    "ntfy": "on",
    "ifttt": "none",
    "weekly_matches": 0,
}

NTFY_VALUES = ("on", "off")
IFTTT_VALUES = ("none", "on", "off", "pending_on", "pending_off")

_LOCK = threading.Lock()

_STATUS_LABELS: dict[tuple[str, str], tuple[str, str]] = {
    ("on", "on"): ("active", "Active"),
    ("on", "pending_off"): ("active", "Active"),
    ("on", "none"): ("waiting", "Waiting for its IFTTT applet"),
    ("on", "off"): ("starting", "Starting: waiting for the IFTTT applet to be switched on"),
    ("on", "pending_on"): ("starting", "Starting: waiting for the IFTTT applet to be switched on"),
    ("off", "on"): ("stopping", "Alerts stopped; IFTTT still spends credits until the applet is switched off"),
    ("off", "pending_off"): ("stopping", "Alerts stopped; IFTTT still spends credits until the applet is switched off"),
    ("off", "pending_on"): ("stopping", "Alerts stopped; IFTTT still spends credits until the applet is switched off"),
    ("off", "off"): ("off", "Deactivated: no alerts, no credits"),
    ("off", "none"): ("off", "Deactivated: no alerts, no credits"),
}


def load_state(path: Path) -> dict[str, dict]:
    """Load the state file; {} when the file is missing."""
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def get_entry(state: Mapping, name: str) -> dict:
    """DEFAULT_ENTRY overlaid with the stored entry for *name*; always a new dict."""
    entry = dict(DEFAULT_ENTRY)
    entry.update(state.get(name, {}))
    return entry


def _validate(entry: Mapping) -> None:
    """Raise ValueError for unknown keys, bad ntfy/ifttt values or a bad weekly_matches."""
    for key in entry:
        if key not in DEFAULT_ENTRY:
            raise ValueError(f"unknown state key: {key!r}")
    if entry["ntfy"] not in NTFY_VALUES:
        raise ValueError(f"ntfy: must be one of {NTFY_VALUES}, got {entry['ntfy']!r}")
    if entry["ifttt"] not in IFTTT_VALUES:
        raise ValueError(f"ifttt: must be one of {IFTTT_VALUES}, got {entry['ifttt']!r}")
    weekly = entry["weekly_matches"]
    if not isinstance(weekly, int) or isinstance(weekly, bool) or weekly < 0:
        raise ValueError(f"weekly_matches: must be an int >= 0, got {weekly!r}")


def update_entry(path: Path, name: str, **changes) -> dict:
    """Load, merge *changes*, validate, save atomically, and return the entry.

    Raises ValueError (writing nothing) for an unknown key, a ntfy/ifttt value
    outside its tuple, or weekly_matches not an int >= 0.
    """
    with _LOCK:
        state = load_state(path)
        entry = get_entry(state, name)
        entry.update(changes)
        _validate(entry)
        state[name] = entry

        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, sort_keys=True)
            f.write("\n")
        os.replace(tmp, path)
        return entry


def status_label(entry: Mapping) -> tuple[str, str]:
    """Return (code, text) for an entry's ntfy/ifttt state pair."""
    key = (entry["ntfy"], entry["ifttt"])
    return _STATUS_LABELS[key]
