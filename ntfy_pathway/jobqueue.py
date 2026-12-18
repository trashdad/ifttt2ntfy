"""Job queue (JSONL): persistent storage for pending and completed jobs."""
from __future__ import annotations

import json
import os
import re
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path

KINDS = ("ifttt_disable", "ifttt_enable", "ifttt_create", "prompt")
MAX_TEXT = 2000

_LOCK = threading.Lock()

_CLEAN_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def clean_text(text: str) -> str:
    """Remove every character below U+0020 except newline; strip. ValueError on empty or >MAX_TEXT."""
    result = _CLEAN_RE.sub("", text).strip()
    if not result:
        raise ValueError("clean_text: result is empty")
    if len(result) > MAX_TEXT:
        raise ValueError(f"clean_text: result longer than {MAX_TEXT}")
    return result


def _utc_now() -> str:
    """Return current UTC time as YYYY-MM-DDTHH:MM:SSZ."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_jobs(path: Path) -> list[dict]:
    """Load all jobs from JSONL file; [] when missing."""
    if not path.exists():
        return []
    jobs = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                jobs.append(json.loads(line))
    return jobs


def _save_jobs(path: Path, jobs: list[dict]) -> None:
    """Atomically rewrite the JSONL file with the given jobs."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        for job in jobs:
            f.write(json.dumps(job, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def enqueue(
    path: Path,
    kind: str,
    *,
    pathway: str = "",
    text: str = "",
    payload: dict | None = None,
    now: str | None = None,
    new_id: str | None = None,
) -> dict:
    """Add a new job to the queue. Returns the job dict."""
    if kind not in KINDS:
        raise ValueError(f"enqueue: kind must be one of {KINDS}, got {kind!r}")

    job = {
        "id": new_id or secrets.token_hex(4),
        "created": now or _utc_now(),
        "kind": kind,
        "pathway": pathway,
        "text": text,
        "payload": payload or {},
        "status": "pending",
        "done_at": "",
        "result": "",
    }

    with _LOCK:
        jobs = _load_jobs(path)
        jobs.append(job)
        _save_jobs(path, jobs)

    return job


def list_jobs(path: Path, status: str | None = None) -> list[dict]:
    """Return all jobs (optionally filtered by status); oldest first. [] when file missing."""
    jobs = _load_jobs(path)
    if status is None:
        return jobs
    return [j for j in jobs if j.get("status") == status]


def get_job(path: Path, job_id: str) -> dict:
    """Return the job with the given ID. KeyError when absent."""
    for job in _load_jobs(path):
        if job["id"] == job_id:
            return job
    raise KeyError(f"get_job: job {job_id!r} not found")


def finish(
    path: Path,
    job_id: str,
    status: str,
    result: str = "",
    now: str | None = None,
) -> dict:
    """Mark a pending job as done, failed, or cancelled. Returns the updated job."""
    if status not in ("done", "failed", "cancelled"):
        raise ValueError(f"finish: status must be done, failed, or cancelled; got {status!r}")

    with _LOCK:
        jobs = _load_jobs(path)
        found = False
        for job in jobs:
            if job["id"] == job_id:
                found = True
                break

        if not found:
            raise KeyError(f"finish: job {job_id!r} not found")

        if job["status"] != "pending":
            raise ValueError(f"finish: job {job_id!r} is not pending (status={job['status']!r})")

        job["status"] = status
        job["result"] = result
        job["done_at"] = now or _utc_now()

        _save_jobs(path, jobs)

    return job


def cancel_pending(path: Path, kind: str, pathway: str, now: str | None = None) -> int:
    """Cancel all pending jobs of the given kind and pathway. Returns count cancelled."""
    if kind not in KINDS:
        raise ValueError(f"cancel_pending: kind must be one of {KINDS}, got {kind!r}")

    with _LOCK:
        jobs = _load_jobs(path)
        cancelled_count = 0
        timestamp = now or _utc_now()

        for job in jobs:
            if job["kind"] == kind and job["pathway"] == pathway and job["status"] == "pending":
                job["status"] = "cancelled"
                job["done_at"] = timestamp
                cancelled_count += 1

        if cancelled_count > 0:
            _save_jobs(path, jobs)

    return cancelled_count
