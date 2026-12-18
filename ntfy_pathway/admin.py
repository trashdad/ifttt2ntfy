"""Run ntfy admin commands over SSH."""
from __future__ import annotations

import shlex
import subprocess
from typing import Callable, Sequence

from .config import ConfigError, Settings


class AdminError(Exception):
    pass


def remote_command(settings: Settings, args: Sequence[str], *, with_password: bool = False) -> list[str]:
    """Build the ssh command list for a remote ntfy admin call.

    Without password: ssh <target> "docker exec <container> ntfy <args>"
    With password:    ssh <target> "read -r NTFY_PASSWORD && export NTFY_PASSWORD
                        && docker exec -e NTFY_PASSWORD <container> ntfy <args>"
    """
    if not settings.ssh_target:
        raise ConfigError("NTFY_SSH_TARGET is not set")
    joined = shlex.join(args)
    if with_password:
        remote = (
            f"read -r NTFY_PASSWORD && export NTFY_PASSWORD && "
            f"docker exec -e NTFY_PASSWORD {settings.container} ntfy {joined}"
        )
    else:
        remote = f"docker exec {settings.container} ntfy {joined}"
    return ["ssh", settings.ssh_target, remote]


def run_ntfy(
    settings: Settings,
    args: Sequence[str],
    *,
    password: str | None = None,
    runner: Callable = subprocess.run,
) -> str:
    """Run an ntfy admin command over SSH and return stdout + stderr.

    Raises ConfigError when there is no SSH target, AdminError on non-zero exit
    (message is stderr), and AdminError on subprocess timeout.
    """
    with_password = password is not None
    cmd = remote_command(settings, args, with_password=with_password)
    stdin = password + "\n" if with_password else None
    try:
        result = runner(cmd, input=stdin, capture_output=True, text=True, check=False, timeout=30)
    except subprocess.TimeoutExpired:
        raise AdminError("ssh timed out after 30s")
    output = (result.stdout or "") + (result.stderr or "")
    if result.returncode != 0:
        raise AdminError(result.stderr)
    return output