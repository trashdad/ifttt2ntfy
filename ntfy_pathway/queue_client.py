"""Client for the dashboard's queue API: bearer-token HTTP calls and job lines."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Callable, Mapping

from ntfy_pathway.config import ConfigError

PREVIEW = 60


class DashboardError(Exception):
    """A call to the dashboard failed: a non-2xx reply or no connection at all."""


def _reason(err: urllib.error.URLError) -> str:
    """Return a one-line reason for a URLError; '' when there is none."""
    text = str(getattr(err, "reason", "") or "")
    return " ".join(text.split())


def _reply(resp) -> dict:
    """Return the parsed JSON body of a reply; DashboardError when it is not JSON."""
    try:
        raw = resp.read()
    except AttributeError as e:
        raise DashboardError("dashboard reply could not be read: " + type(e).__name__) from e
    except OSError as e:
        raise DashboardError("dashboard reply could not be read: " + type(e).__name__) from e
    try:
        obj = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as e:
        raise DashboardError("dashboard reply is not JSON: " + type(e).__name__) from e
    if not isinstance(obj, dict):
        raise DashboardError("dashboard reply is not a JSON object")
    return obj


def api(env: Mapping[str, str], method: str, path: str, payload: dict | None = None, *,
        opener: Callable = urllib.request.urlopen, timeout: float = 15) -> dict:
    """Call the dashboard API and return the parsed JSON reply.

    URL is env["DASHBOARD_URL"] without a trailing "/" plus path; the bearer
    header carries env["DASHBOARD_TOKEN"]. A payload becomes a JSON body with
    Content-Type: application/json. Missing DASHBOARD_URL or DASHBOARD_TOKEN
    raises ConfigError naming the key; an HTTP reply that is not 2xx and a
    connection failure both raise DashboardError.
    """
    base_url = env.get("DASHBOARD_URL") or ""
    if not base_url.strip():
        raise ConfigError("DASHBOARD_URL is not set; put it in .env as DASHBOARD_URL=http://127.0.0.1:7777")
    token = env.get("DASHBOARD_TOKEN") or ""
    if not token.strip():
        raise ConfigError("DASHBOARD_TOKEN is not set; put the token from the server .env in your .env")

    req = urllib.request.Request(base_url.rstrip("/") + path, method=method)
    req.add_header("Authorization", "Bearer " + token)
    if payload is not None:
        req.add_header("Content-Type", "application/json")
        req.data = json.dumps(payload).encode("utf-8")

    try:
        resp = opener(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace") if e.fp else ""
        raise DashboardError(f"dashboard returned {e.code}: {' '.join(body.split())}") from e
    except urllib.error.URLError as e:
        raise DashboardError("dashboard unreachable: " + (_reason(e) or "no reason given")) from e
    except (TimeoutError, OSError) as e:
        # A connection that never completed (socket timeout, refused, reset).
        raise DashboardError("dashboard unreachable: " + str(e)) from e

    return _reply(resp)


def format_job(job: Mapping) -> str:
    """Return one job as a line: id, kind, pathway (or '-') and a text preview."""
    text = job.get("text", "") or ""
    if not isinstance(text, str):
        text = str(text)
    text = text.replace("\n", " ").replace("\r", " ")[:PREVIEW]
    return f"{job.get('id', '')}  {job.get('kind', '')}  {job.get('pathway', '') or '-'}  {text}".rstrip()
