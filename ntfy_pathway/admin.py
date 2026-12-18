"""Run ntfy admin commands over SSH."""
from __future__ import annotations

import re
import secrets
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

from .config import ConfigError, Settings, parse_env_file, token_path, write_token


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
    except OSError as e:
        raise AdminError(f"could not run ssh: {e.strerror or type(e).__name__}") from e
    output = (result.stdout or "") + (result.stderr or "")
    if result.returncode != 0:
        lines = [ln.strip() for ln in (result.stderr or "").splitlines() if ln.strip()]
        raise AdminError(lines[-1] if lines else f"remote command failed (exit {result.returncode})")
    return output


USER_RE = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,31}$"
PREFIX_RE = r"^[a-z0-9][a-z0-9_-]{0,39}$"

_TOKEN_RE = re.compile(r"tk_[A-Za-z0-9]+")


@dataclass(frozen=True)
class ProvisionResult:
    user: str
    pattern: str
    permission: str
    created: bool
    token_path: Path | None
    password: str | None


def provision(settings: Settings, user: str, prefix: str, *, read: bool = False,
              rotate: bool = False, runner: Callable = subprocess.run) -> ProvisionResult:
    """Ensure an ntfy user exists with scoped access and (for writers) a token.

    Writer users (read=False) get a token saved to secrets/<user>.env; reader users
    (read=True) get no token — a password is returned only for new users and when
    rotating. Raises ValueError for a user or prefix not matching its regex, before
    any runner call, and AdminError on remote failure.
    """
    if not re.fullmatch(USER_RE, user):
        raise ValueError(f"invalid user name: {user!r}")
    if not re.fullmatch(PREFIX_RE, prefix):
        raise ValueError(f"invalid topic prefix: {prefix!r}")

    permission = "read-only" if read else "write-only"
    pattern = f"{prefix}-*"

    listing = run_ntfy(settings, ["user", "list"], runner=runner)
    exists = re.search(rf"^user {re.escape(user)} \(", listing, re.MULTILINE) is not None

    created = not exists
    password: str | None = None
    if exists:
        if read and rotate:
            password = secrets.token_urlsafe(24)
            run_ntfy(settings, ["user", "change-pass", user], password=password, runner=runner)
    else:
        password = secrets.token_urlsafe(24)
        run_ntfy(settings, ["user", "add", "--role=user", user], password=password, runner=runner)

    run_ntfy(settings, ["access", user, pattern, permission], runner=runner)

    if read:
        return ProvisionResult(user=user, pattern=pattern, permission=permission,
                               created=created, token_path=None, password=password)

    stored = parse_env_file(token_path(settings, user)).get("NTFY_TOKEN", "")
    if stored and not rotate:
        return ProvisionResult(user=user, pattern=pattern, permission=permission,
                               created=created, token_path=token_path(settings, user),
                               password=None)

    if rotate and stored:
        run_ntfy(settings, ["token", "remove", user, stored], runner=runner)
    out = run_ntfy(settings, ["token", "add", user], runner=runner)
    match = _TOKEN_RE.search(out)
    if not match:
        raise AdminError(f"no token in output of token add {user}")
    return ProvisionResult(user=user, pattern=pattern, permission=permission,
                           created=created, token_path=write_token(settings, user, match.group()),
                           password=None)
