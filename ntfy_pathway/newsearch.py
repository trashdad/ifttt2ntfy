"""Create a new search pathway from form input."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Mapping, Sequence
from urllib.parse import urlencode

from ntfy_pathway.catalog import save_private
from ntfy_pathway.jobqueue import enqueue
from ntfy_pathway.pathway import Pathway, validate_pathway
from ntfy_pathway.state import update_entry

WEEKLY_ERROR = "weekly_matches: count last week's posts on the Reddit preview and enter the number"


def monthly_credits(weekly_matches: int) -> int:
    """Return the estimated monthly IFTTT credits spent by *weekly_matches* matches."""
    return weekly_matches * 1505 // 10


def reddit_preview_url(subreddits: Sequence[str], query: str) -> str:
    """Return a Reddit search URL previewing *query* in *subreddits*, newest first."""
    return ("https://www.reddit.com/r/" + "+".join(subreddits) + "/search/?"
            + urlencode({"q": query, "restrict_sr": "1", "sort": "new", "t": "week"}))


def parse_subreddits(text: str) -> tuple[str, ...]:
    """Split *text* on whitespace, `,` and `+`; drop a leading `/r/` or `r/`; drop empties."""
    result = []
    for part in re.split(r"[\s,+]+", text):
        if part.startswith("/r/"):
            part = part[3:]
        elif part.startswith("r/"):
            part = part[2:]
        if part:
            result.append(part)
    return tuple(result)


def parse_weekly(text: str) -> int:
    """Return *text* as a whole number >= 0; ValueError otherwise."""
    if not re.fullmatch(r"\d+", text.strip()):
        raise ValueError(WEEKLY_ERROR)
    return int(text.strip())


def build_pathway(form: Mapping[str, str]) -> Pathway:
    """Build and validate a Pathway from a form's string fields. Every value is stripped."""
    name = form.get("name", "").strip()
    subreddits = parse_subreddits(form.get("subreddits", ""))
    priority_text = form.get("priority", "").strip()
    if not re.fullmatch(r"\d+", priority_text):
        raise ValueError("priority: must be a number from 1 to 5")
    p = Pathway(
        name=name,
        description=form.get("description", "").strip(),
        topic="ift-" + name,
        subreddits=subreddits,
        query=form.get("query", "").strip(),
        priority=int(priority_text),
        tags=tuple(t for t in re.split(r"[\s,]+", form.get("tags", "")) if t),
        email=form.get("email", "").strip() == "on",
        title_in="url",
        publisher=None,
    )
    return validate_pathway(p)


def create_search(root: Path, form: Mapping[str, str], *, state_path: Path,
                  queue_path: Path) -> tuple[Pathway, dict]:
    """Create a private pathway from *form*, record its state, and queue ifttt_create.

    build_pathway and parse_weekly run before anything is written, so a ValueError
    leaves no file, state or job behind. Returns (pathway, job).
    """
    pathway = build_pathway(form)
    weekly = parse_weekly(form.get("weekly_matches", ""))
    path = save_private(root, pathway)
    update_entry(state_path, pathway.name, weekly_matches=weekly)
    job = enqueue(queue_path, "ifttt_create", pathway=pathway.name,
                  payload={"toml": path.read_text(encoding="utf-8"), "topic": pathway.topic})
    return pathway, job


