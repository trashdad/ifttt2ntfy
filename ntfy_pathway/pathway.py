"""Pathway files: load and validate."""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping
from urllib.parse import quote

from ntfy_pathway.config import ConfigError, Settings
from ntfy_pathway.publish import TOPIC_RE

MESSAGE_URL = "https://www.reddit.com/message/compose/?to={author}"

HOSTILE_SAMPLE: dict[str, str] = {
    "Title": 'SELFTEST [USA-NY] [H] RTX 3060 12GB "Like New" & 27" monitor #1 + 50% off 🖥️ [W] PayPal',
    "PostURL": "https://www.reddit.com/r/hardwareswap/comments/abc123/selftest/",
    "Author": "Some_Seller-42",
    "Subreddit": "hardwareswap",
}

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


def fill(template: str, sample: Mapping[str, str]) -> str:
    """Simulate IFTTT's {{X}} substitution for the maker channel.

    `<<<{{X}}>>>` becomes the percent-encoded sample value (quote safe=""),
    so the value survives the ntfy URL round-trip.  A bare `{{X}}` becomes
    the raw sample value.
    """
    result = re.sub(r"<<<\{\{(\w+)\}\}>>>",
                    lambda m: quote(sample[m.group(1)], safe=""),
                    template)
    return re.sub(r"\{\{(\w+)\}\}", lambda m: sample[m.group(1)], result)


def render(pathway: Pathway, settings: Settings, token: str) -> dict:
    """Build the IFTTT applet settings dict for one pathway."""
    if pathway.email and settings.alert_email is None:
        raise ConfigError("ALERT_EMAIL is not set")

    # URL algorithm: static text percent-encoded with quote(safe=""),
    # ingredient slots inserted raw as <<<{{X}}>>>.
    params: list[str] = []
    if pathway.title_in == "url":
        params.append("title=<<<{{Title}}>>>")
    params.append("click=<<<{{PostURL}}>>>")
    params.append("priority=" + str(pathway.priority))
    if pathway.tags:
        params.append("tags=" + quote(",".join(pathway.tags), safe=""))
    actions_value = ("view, Open post, <<<{{PostURL}}>>>; view, Message seller, "
                     + MESSAGE_URL.replace("{author}", "<<<{{Author}}>>>"))
    # Encode static text but preserve ingredient slots raw
    parts = re.split(r"(<<<\{\{\w+\}\}>>>)", actions_value)
    encoded_actions = "".join(
        p if p.startswith("<<<{{") else quote(p, safe="") for p in parts
    )
    params.append("actions=" + encoded_actions)

    url = settings.base_url + "/" + pathway.topic + "?" + "&".join(params)

    headers = ["Authorization: Bearer " + token]
    if pathway.email:
        headers.append("Email: " + settings.alert_email)
    if pathway.title_in == "header":
        headers.append("Title: {{Title}}")

    return {
        "name": "Reddit " + pathway.name + " → ntfy " + pathway.topic,
        "description": pathway.description,
        "trigger": {
            "service_slug": "reddit",
            "slug": "new_post_in_subreddit",
            "fields": {
                "subreddit": "+".join(pathway.subreddits),
                "query": pathway.query,
                "nsfw": "any",
                "media_type": "any",
            },
        },
        "action": {
            "service_slug": "maker_webhooks",
            "slug": "make_web_request",
            "fields": {
                "url": url,
                "method": "POST",
                "content_type": "text/plain",
                "additional_headers": "\n".join(headers),
                "body": "u/{{Author}} · r/{{Subreddit}}",
            },
        },
    }
