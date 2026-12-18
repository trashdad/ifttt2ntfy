"""Publishing to ntfy via HTTP POST."""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from email.header import Header
from typing import Callable, Mapping, Sequence

from ntfy_pathway.config import Settings

TOPIC_RE = r"^[A-Za-z0-9_-]{1,64}$"


class PublishError(Exception):
    def __init__(self, status: int, response: str = ""):
        super().__init__(f"ntfy returned {status}: {response}")
        self.status = status


def _encode_header_value(value: str) -> str:
    """Return value as-is if Latin-1 encodable, else RFC 2047 encoded."""
    try:
        value.encode("latin-1")
    except UnicodeEncodeError:
        return Header(value, "utf-8").encode()
    return value


def post_raw(url: str, body: str, headers: Mapping[str, str], *,
             opener: Callable = urllib.request.urlopen,
             timeout: float = 15) -> dict:
    """POST body to url with the given headers. Returns parsed JSON reply."""
    req = urllib.request.Request(url, method="POST", data=body.encode("utf-8"))
    for k, v in headers.items():
        req.add_header(k, _encode_header_value(v))

    try:
        resp = opener(req, timeout=timeout)
        raw = resp.read()
    except urllib.error.HTTPError as e:
        resp_body = e.read().decode("utf-8", errors="replace") if e.fp else ""
        raise PublishError(e.code, resp_body) from e
    except urllib.error.URLError as e:
        raise PublishError(0, str(e)) from e
    except OSError as e:
        raise PublishError(0, str(e) or type(e).__name__) from e

    try:
        return json.loads(raw.decode("utf-8"))
    except ValueError as e:
        raise PublishError(getattr(resp, "status", 0), "reply is not JSON") from e


def send(settings: Settings, topic: str, message: str, *,
         token: str,
         title: str | None = None,
         click: str | None = None,
         priority: int | None = None,
         tags: Sequence[str] | None = None,
         email: str | None = None,
         opener: Callable = urllib.request.urlopen) -> dict:
    """Send a message to a topic. Returns parsed JSON reply from ntfy."""
    if not re.fullmatch(TOPIC_RE, topic):
        raise ValueError(f"invalid topic: {topic!r}")

    params: list[tuple[str, str]] = []
    if title is not None:
        params.append(("title", title))
    if click is not None:
        params.append(("click", click))
    if priority is not None:
        params.append(("priority", str(priority)))
    if tags is not None:
        params.append(("tags", ",".join(tags)))
    if email is not None:
        params.append(("email", email))

    url = settings.base_url + "/" + topic
    if params:
        url += "?" + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)

    headers = {"Authorization": f"Bearer {token}"}
    return post_raw(url, message, headers, opener=opener)
