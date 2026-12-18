"""Completing a job updates state."""
from __future__ import annotations

from pathlib import Path

from ntfy_pathway.jobqueue import enqueue, finish
from ntfy_pathway.state import get_entry, load_state, update_entry


def complete_job(
    state_path: Path,
    queue_path: Path,
    job_id: str,
    status: str,
    *,
    result: str = "",
    applet_id: str = "",
    applet_url: str = "",
) -> dict:
    """Complete a job and update state accordingly.

    Calls finish first (so KeyError/ValueError pass through). Only when
    status == "done", updates state by job kind.
    """
    # Call finish first - errors pass through
    job = finish(queue_path, job_id, status, result=result)

    # Only update state when job is done
    if status != "done":
        return job

    kind = job["kind"]
    pathway = job.get("pathway", "")

    if kind == "ifttt_disable":
        update_entry(state_path, pathway, ifttt="off")

    elif kind == "ifttt_enable":
        update_entry(state_path, pathway, ifttt="on")

    elif kind == "ifttt_create":
        # Save the applet info and mark ifttt as on
        update_entry(state_path, pathway, applet_id=applet_id, applet_url=applet_url, ifttt="on")

        # Check if this pathway was deactivated while waiting
        entry = get_entry(load_state(state_path), pathway)
        if entry["ntfy"] == "off":
            # Queue a disable job and set ifttt to pending_off
            enqueue(queue_path, "ifttt_disable", pathway=pathway,
                    payload={"applet_id": applet_id, "applet_url": applet_url})
            update_entry(state_path, pathway, ifttt="pending_off")

    # kind == "prompt" → no state change

    return job