"""Settings and .env parsing."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

KNOWN_KEYS: tuple[str, ...] = (
    "NTFY_BASE_URL",
    "NTFY_SSH_TARGET",
    "NTFY_CONTAINER",
    "NTFY_IFTTT_USER",
    "NTFY_PHONE_USER",
    "NTFY_ADMIN_TOPIC",
    "ALERT_EMAIL",
    "SECRETS_DIR",
    "DASHBOARD_BIND",
    "DASHBOARD_PORT",
    "DASHBOARD_TOKEN",
    "DASHBOARD_URL",
    "NTFY_HOST_ADMIN_URL",
    "IFTTT_MONTHLY_BUDGET",
    "SECRET_SCAN_EXTRA",
)


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Settings:
    base_url: str
    ssh_target: str | None
    container: str
    ifttt_user: str
    phone_user: str
    alert_email: str | None
    secrets_dir: Path


def parse_env_file(path: Path) -> dict[str, str]:
    """Parse a .env-style file into a dict. Missing file returns {}."""
    if not path.exists():
        return {}
    result: dict[str, str] = {}
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip()
            # Strip one pair of matching surrounding quotes
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
                value = value[1:-1]
            result[key] = value
    return result


def merged_env(env_path: Path = Path(".env"), environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """Merge file values with environ. For each KNOWN_KEY present in environ, environ wins."""
    env = parse_env_file(env_path)
    if environ is None:
        environ = os.environ
    for key in KNOWN_KEYS:
        if key in environ:
            env[key] = environ[key]
    return env


def load_settings(env_path: Path = Path(".env"), environ: Mapping[str, str] | None = None) -> Settings:
    """Build a Settings object from merged environment."""
    env = merged_env(env_path, environ)

    base_url = env.get("NTFY_BASE_URL", "")
    if not base_url:
        raise ConfigError("NTFY_BASE_URL is not set; copy .env.example to .env and fill it in")

    # Strip trailing slash
    base_url = base_url.rstrip("/")

    ssh_target = env.get("NTFY_SSH_TARGET", "")
    alert_email = env.get("ALERT_EMAIL", "")

    container = env.get("NTFY_CONTAINER") or "ntfy"
    ifttt_user = env.get("NTFY_IFTTT_USER") or "ifttt"
    phone_user = env.get("NTFY_PHONE_USER") or "phone"
    secrets_dir = Path(env.get("SECRETS_DIR") or "secrets")

    return Settings(
        base_url=base_url,
        ssh_target=ssh_target or None,
        container=container,
        ifttt_user=ifttt_user,
        phone_user=phone_user,
        alert_email=alert_email or None,
        secrets_dir=secrets_dir,
    )


def token_path(settings: Settings, user: str) -> Path:
    """Path of the token file for a user."""
    return settings.secrets_dir / f"{user}.env"


def write_token(settings: Settings, user: str, token: str) -> Path:
    """Write NTFY_TOKEN=<token> to the user's token file, mode 0600."""
    path = token_path(settings, user)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"NTFY_TOKEN={token}\n")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path


def read_token(settings: Settings, user: str) -> str:
    """Read the user's token from the token file. Missing file or key raises ConfigError."""
    env = parse_env_file(token_path(settings, user))
    token = env.get("NTFY_TOKEN", "")
    if not token:
        raise ConfigError(
            f"no token for {user}; run: python3 -m ntfy_pathway provision {user} --prefix <prefix>")
    return token
