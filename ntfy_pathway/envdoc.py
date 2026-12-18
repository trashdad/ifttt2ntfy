"""Settings catalog with masking."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from ntfy_pathway.config import KNOWN_KEYS


@dataclass(frozen=True)
class EnvVar:
    name: str
    kind: str
    required: bool
    what: str


ENV_VARS: tuple[EnvVar, ...] = (
    EnvVar("NTFY_BASE_URL", "private", True, "Address of your ntfy server, as phones and IFTTT reach it."),
    EnvVar("NTFY_SSH_TARGET", "private", True, "SSH login used to run ntfy admin commands on the ntfy host."),
    EnvVar("NTFY_CONTAINER", "public", False, "Name of the ntfy Docker container (default ntfy)."),
    EnvVar("NTFY_IFTTT_USER", "public", False, "ntfy user IFTTT publishes as; write-only on ift-* (default ifttt)."),
    EnvVar("NTFY_PHONE_USER", "public", False, "ntfy user your phone and browser log in as; read-only on ift-* (default phone)."),
    EnvVar("NTFY_ADMIN_TOPIC", "public", False, "Topic for dashboard notes and test emails. Empty turns the notes off."),
    EnvVar("ALERT_EMAIL", "private", False, "Address that receives email alerts and the test email."),
    EnvVar("SECRETS_DIR", "public", False, "Folder holding token files (default secrets)."),
    EnvVar("DASHBOARD_BIND", "private", False, "Address the dashboard listens on: the server's VPN or LAN address (default 127.0.0.1)."),
    EnvVar("DASHBOARD_PORT", "public", False, "Port the dashboard listens on (default 7777)."),
    EnvVar("DASHBOARD_TOKEN", "secret", True, "Password for the dashboard and its API. At least 24 characters."),
    EnvVar("DASHBOARD_URL", "private", False, "Where the queue command finds the dashboard. Set it on the machine the orchestrator runs on."),
    EnvVar("NTFY_HOST_ADMIN_URL", "private", False, "Optional link to the web admin page of the machine that runs the ntfy container."),
    EnvVar("IFTTT_MONTHLY_BUDGET", "public", False, "IFTTT credits per month this kit may plan for (default 8000)."),
    EnvVar("SECRET_SCAN_EXTRA", "secret", False, "Extra private words the pre-commit scan blocks, comma-separated."),
)


def mask(value: str, kind: str) -> str:
    """Mask a value based on its kind.

    - empty: "(not set)"
    - secret: "set (<n> chars)"
    - private: first 2 chars + "***" + last 2 if 8+ chars, else "***"
    - public: the value itself
    """
    if not value:
        return "(not set)"

    if kind == "secret":
        return f"set ({len(value)} chars)"

    if kind == "private":
        if len(value) >= 8:
            return value[:2] + "***" + value[-2:]
        return "***"

    # public
    return value


def env_rows(env: Mapping[str, str]) -> list[dict]:
    """Build a table of environment settings with masked values and status."""
    rows = []

    for var in ENV_VARS:
        value = env.get(var.name, "")
        shown = mask(value, var.kind)

        if value:
            status = "ok"
        elif var.required:
            status = "missing"
        else:
            status = "optional"

        rows.append({
            "name": var.name,
            "shown": shown,
            "status": status,
            "what": var.what,
        })

    return rows