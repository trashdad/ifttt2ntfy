"""ntfy server settings check (SMTP diagnosis)."""
from __future__ import annotations

import shlex
import subprocess
from dataclasses import dataclass
from typing import Mapping

from .admin import AdminError
from .config import ConfigError, Settings
from .envdoc import mask


@dataclass(frozen=True)
class ServerVar:
    name: str
    kind: str
    what: str
    want: str


SERVER_VARS: tuple[ServerVar, ...] = (
    ServerVar("NTFY_BASE_URL", "private", "Public address of the server. Needed for iPhone alerts and email.", "your ntfy server address"),
    ServerVar("NTFY_AUTH_DEFAULT_ACCESS", "public", "What people without a login may do.", "deny-all"),
    ServerVar("NTFY_AUTH_FILE", "public", "Where users and access rules are stored.", "a path on a mapped volume"),
    ServerVar("NTFY_BEHIND_PROXY", "public", "Tells ntfy a reverse proxy is in front of it.", "true when a proxy is used"),
    ServerVar("NTFY_UPSTREAM_BASE_URL", "public", "Lets iPhones be woken through ntfy.sh.", "https://ntfy.sh"),
    ServerVar("NTFY_SMTP_SENDER_ADDR", "private", "Mail server ntfy sends through.", "host:port, usually port 587"),
    ServerVar("NTFY_SMTP_SENDER_USER", "private", "Login for that mail server.", "your mail login"),
    ServerVar("NTFY_SMTP_SENDER_PASS", "secret", "App password for that login.", "an app password, not your main password"),
    ServerVar("NTFY_SMTP_SENDER_FROM", "private", "Address the emails come from.", "an address the mail account may send as"),
)


def inspect_command(settings: Settings) -> list[str]:
    """Build the ssh command to inspect the ntfy container."""
    if not settings.ssh_target:
        raise ConfigError("NTFY_SSH_TARGET is not set")
    remote = shlex.join(["docker", "inspect", settings.container, "--format", "{{range .Config.Env}}{{println .}}{{end}}"])
    return ["ssh", settings.ssh_target, remote]


def fetch_container_env(settings: Settings, *, runner=subprocess.run) -> dict[str, str]:
    """Fetch container environment variables via docker inspect."""
    cmd = inspect_command(settings)
    try:
        result = runner(cmd, input=None, capture_output=True, text=True, check=False, timeout=30)
    except subprocess.TimeoutExpired:
        raise AdminError("ssh timed out after 30s")

    if result.returncode != 0:
        raise AdminError(result.stderr)

    env: dict[str, str] = {}
    for line in result.stdout.split("\n"):
        if not line or "=" not in line:
            continue
        key, _, value = line.partition("=")
        env[key] = value

    return env


def server_rows(env: Mapping[str, str]) -> list[dict]:
    """Build a table of server settings with masked values and status."""
    rows = []

    for var in SERVER_VARS:
        value = env.get(var.name, "")
        shown = mask(value, var.kind)

        if value:
            status = "ok"
        else:
            status = "missing"

        rows.append({
            "name": var.name,
            "shown": shown,
            "status": status,
            "what": var.what,
            "want": var.want,
        })

    return rows


def smtp_findings(env: Mapping[str, str]) -> list[str]:
    """Diagnose SMTP configuration problems."""
    findings = []

    base_url = env.get("NTFY_BASE_URL", "")
    if not base_url:
        findings.append("NTFY_BASE_URL is not set")

    addr = env.get("NTFY_SMTP_SENDER_ADDR", "")
    if not addr:
        findings.append("NTFY_SMTP_SENDER_ADDR is not set")
    else:
        if ":" not in addr:
            findings.append("NTFY_SMTP_SENDER_ADDR has no port; it must be host:port, for example ending in :587")
        else:
            host, _, port = addr.rpartition(":")
            if port == "465":
                findings.append("NTFY_SMTP_SENDER_ADDR uses port 465; ntfy needs a STARTTLS port, normally 587")

    user = env.get("NTFY_SMTP_SENDER_USER", "")
    if not user:
        findings.append("NTFY_SMTP_SENDER_USER is not set")

    password = env.get("NTFY_SMTP_SENDER_PASS", "")
    if not password:
        findings.append("NTFY_SMTP_SENDER_PASS is not set")

    sender = env.get("NTFY_SMTP_SENDER_FROM", "")
    if not sender:
        findings.append("NTFY_SMTP_SENDER_FROM is not set")

    return findings
