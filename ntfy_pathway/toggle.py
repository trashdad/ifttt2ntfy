"""Deactivate and reactivate a search."""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from ntfy_pathway.admin import AdminError, USER_RE, run_ntfy
from ntfy_pathway.config import ConfigError, Settings
from ntfy_pathway.jobqueue import cancel_pending, enqueue
from ntfy_pathway.pathway import Pathway
from ntfy_pathway.state import get_entry, load_state, update_entry

# A topic that goes into the ntfy command line must start with a letter or digit,
# so a value like --reset or -r can never be read as an option.
ARG_TOPIC_RE = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$"


@dataclass(frozen=True)
class ToggleResult:
    pathway: str
    ntfy_ok: bool
    ntfy_error: str
    ifttt: str
    job_id: str
    cancelled: int


def deny_access(settings: Settings, user: str, topic: str, *, runner: Callable = subprocess.run) -> None:
    """Run `ntfy access <user> <topic> deny`.

    Raises ValueError before any runner call unless user matches USER_RE and topic matches ARG_TOPIC_RE.
    """
    if not re.fullmatch(USER_RE, user):
        raise ValueError(f"invalid user name: {user!r}")
    if not re.fullmatch(ARG_TOPIC_RE, topic):
        raise ValueError(f"invalid topic: {topic!r}")

    run_ntfy(settings, ["access", user, topic, "deny"], runner=runner)


def reset_access(settings: Settings, user: str, topic: str, *, runner: Callable = subprocess.run) -> None:
    """Run `ntfy access --reset <user> <topic>`.

    Raises ValueError before any runner call unless user matches USER_RE and topic matches ARG_TOPIC_RE.
    """
    if not re.fullmatch(USER_RE, user):
        raise ValueError(f"invalid user name: {user!r}")
    if not re.fullmatch(ARG_TOPIC_RE, topic):
        raise ValueError(f"invalid topic: {topic!r}")

    run_ntfy(settings, ["access", "--reset", user, topic], runner=runner)


def deactivate(settings: Settings, pathway: Pathway, *, state_path: Path, queue_path: Path,
               runner: Callable = subprocess.run) -> ToggleResult:
    """Deactivate a search: deny the topic and queue an IFTTT disable job.

    Returns ToggleResult with pathway name, ntfy success/error, new ifttt state,
    job_id (empty if no job), and cancelled count.
    """
    user = pathway.publisher or settings.ifttt_user
    topic = pathway.topic

    ntfy_ok = True
    ntfy_error = ""

    # Step 1: deny_access
    try:
        deny_access(settings, user, topic, runner=runner)
        update_entry(state_path, pathway.name, ntfy="off")
    except (AdminError, ConfigError) as e:
        ntfy_ok = False
        ntfy_error = str(e)

    # Step 2: by entry's ifttt value
    entry = get_entry(load_state(state_path), pathway.name)
    ifttt = entry["ifttt"]

    job_id = ""
    cancelled = 0

    if ifttt == "on":
        # Queue ifttt_disable job
        payload = {"applet_id": entry["applet_id"], "applet_url": entry["applet_url"]}
        job = enqueue(queue_path, "ifttt_disable", pathway=pathway.name, payload=payload)
        job_id = job["id"]
        update_entry(state_path, pathway.name, ifttt="pending_off")
        ifttt = "pending_off"

    elif ifttt == "pending_on":
        # Cancel pending ifttt_enable job
        cancelled = cancel_pending(queue_path, "ifttt_enable", pathway.name)
        update_entry(state_path, pathway.name, ifttt="off")
        ifttt = "off"

    # else: no change

    return ToggleResult(
        pathway=pathway.name,
        ntfy_ok=ntfy_ok,
        ntfy_error=ntfy_error,
        ifttt=ifttt,
        job_id=job_id,
        cancelled=cancelled,
    )


def reactivate(settings: Settings, pathway: Pathway, *, state_path: Path, queue_path: Path,
               runner: Callable = subprocess.run) -> ToggleResult:
    """Reactivate a search: reset the access rule and queue an IFTTT enable job.

    Returns ToggleResult with pathway name, ntfy success/error, new ifttt state,
    job_id (empty if no job), and cancelled count.
    """
    user = pathway.publisher or settings.ifttt_user
    topic = pathway.topic

    ntfy_ok = True
    ntfy_error = ""

    # Step 1: reset_access
    try:
        reset_access(settings, user, topic, runner=runner)
        update_entry(state_path, pathway.name, ntfy="on")
    except (AdminError, ConfigError) as e:
        ntfy_ok = False
        ntfy_error = str(e)

    # Step 2: by entry's ifttt value
    entry = get_entry(load_state(state_path), pathway.name)
    ifttt = entry["ifttt"]

    job_id = ""
    cancelled = 0

    if ifttt == "off":
        # Queue ifttt_enable job
        payload = {"applet_id": entry["applet_id"], "applet_url": entry["applet_url"]}
        job = enqueue(queue_path, "ifttt_enable", pathway=pathway.name, payload=payload)
        job_id = job["id"]
        update_entry(state_path, pathway.name, ifttt="pending_on")
        ifttt = "pending_on"

    elif ifttt == "pending_off":
        # Cancel pending ifttt_disable job
        cancelled = cancel_pending(queue_path, "ifttt_disable", pathway.name)
        update_entry(state_path, pathway.name, ifttt="on")
        ifttt = "on"

    # else: no change

    return ToggleResult(
        pathway=pathway.name,
        ntfy_ok=ntfy_ok,
        ntfy_error=ntfy_error,
        ifttt=ifttt,
        job_id=job_id,
        cancelled=cancelled,
    )
