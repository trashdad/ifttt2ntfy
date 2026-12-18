"""Pathway files: load and validate."""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from ntfy_pathway.publish import TOPIC_RE

NAME_RE = r"^[a-z0-9-]{2,30}$"
SUBREDDIT_RE = r"^[A-Za-z0-9_]{2,21}$"


@dataclass(frozen=True)
class Pathway:
    name: str
    description: str
    topic: str
    subreddits: tuple[str, ...]
    query: str
    priority: int
    tags: tuple[str, ...]
    email: bool
    title_in: str
    publisher: str | None


def validate_pathway(p: Pathway) -> Pathway:
    """Return p, or raise ValueError("<field>: <reason>") for invalid values."""
    if not re.fullmatch(NAME_RE, p.name):
        raise ValueError(f"name: must match {NAME_RE!r}")
    if not re.fullmatch(TOPIC_RE, p.topic):
        raise ValueError(f"topic: must match {TOPIC_RE!r}")
    if not p.subreddits:
        raise ValueError("subreddits: must not be empty")
    for sub in p.subreddits:
        if not re.fullmatch(SUBREDDIT_RE, sub):
            raise ValueError(f"subreddits: {sub!r} must match {SUBREDDIT_RE!r}")
    if not p.query.strip():
        raise ValueError("query: must not be empty (credit guard)")
    if not isinstance(p.priority, int) or isinstance(p.priority, bool) or not (1 <= p.priority <= 5):
        raise ValueError("priority: must be an int in 1-5")
    if p.title_in not in ("url", "header"):
        raise ValueError("title_in: must be 'url' or 'header'")
    return p


def load_pathway(path: Path) -> Pathway:
    """Load a pathway from a TOML file and validate it."""
    with open(path, "rb") as f:
        data = tomllib.load(f)

    return validate_pathway(Pathway(
        name=data["name"],
        description=data.get("description", ""),
        topic=data["topic"],
        subreddits=tuple(data["subreddits"]),
        query=data["query"],
        priority=data["priority"],
        tags=tuple(data.get("tags", ())),
        email=data.get("email", False),
        title_in=data.get("title_in", "url"),
        publisher=data.get("publisher"),
    ))
