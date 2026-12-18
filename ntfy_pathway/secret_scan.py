"""Secret detection — scan text for leaked values and tokens."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from typing import Mapping, Sequence, TextIO
from urllib.parse import urlsplit

TOKEN_RE = re.compile(r"tk_[A-Za-z0-9]{29}")

SAFE_VALUES: frozenset[str] = frozenset({
    "https://ntfy.example.com",
    "ntfy.example.com",
    "root@ntfy-host",
    "ntfy-host",
    "you@example.com",
    "127.0.0.1",
    "localhost",
    "http://127.0.0.1:7777",
})

_URL_KEYS = ("NTFY_BASE_URL", "DASHBOARD_URL", "NTFY_HOST_ADMIN_URL")


def blocked_values(env: Mapping[str, str]) -> dict[str, str]:
    """Return a mapping of label → value for all secret values to watch for."""
    result: dict[str, str] = {}

    def _add(label: str, value: str) -> None:
        if not value or len(value) < 4 or value in SAFE_VALUES:
            return
        result[label] = value

    for key in _URL_KEYS:
        value = env.get(key, "")
        if not value:
            continue
        _add(key, value)
        try:
            hostname = urlsplit(value).hostname
            if hostname:
                _add(f"{key} host", hostname)
        except ValueError:
            pass

    for key in ("NTFY_SSH_TARGET", "ALERT_EMAIL", "DASHBOARD_TOKEN", "DASHBOARD_BIND"):
        value = env.get(key, "")
        if not value:
            continue
        _add(key, value)
        if key == "NTFY_SSH_TARGET" and "@" in value:
            _add(f"{key} host", value.split("@", 1)[1])

    extra = env.get("SECRET_SCAN_EXTRA", "")
    if extra:
        for i, item in enumerate(extra.split(",")):
            _add(f"SECRET_SCAN_EXTRA[{i}]", item.strip())

    return result


def find_leaks(text: str, blocked: Mapping[str, str]) -> list[str]:
    """Return a list of labels for detected secrets. Never returns the values themselves."""
    leaks: list[str] = []

    if TOKEN_RE.search(text):
        leaks.append("ntfy token")

    text_lower = text.lower()
    for label, value in blocked.items():
        if value.lower() in text_lower:
            leaks.append(label)

    return leaks


def main(argv: Sequence[str] | None = None, *, cwd: Path | None = None,
         out: TextIO = sys.stdout) -> int:
    """Scan git-tracked (or staged) files for secrets. Returns 0 when clean, 1 when leaks found."""
    from ntfy_pathway.config import parse_env_file

    if argv is None:
        argv = []
    cwd = Path(cwd) if cwd else Path.cwd()

    # Load environment for blocked values
    env_path = cwd / ".env"
    env = parse_env_file(env_path)
    blocked = blocked_values(env)

    # Determine which files to scan
    all_mode = "--all" in argv
    try:
        if all_mode:
            result = subprocess.run(
                ["git", "ls-files", "-z"],
                cwd=cwd, capture_output=True, check=True
            )
        else:
            result = subprocess.run(
                ["git", "diff", "--cached", "--name-only", "-z", "--diff-filter=ACMRT"],
                cwd=cwd, capture_output=True, check=True
            )
    except subprocess.CalledProcessError as e:
        first_line = e.stderr.split(b"\n")[0].decode("utf-8", errors="replace") if e.stderr else ""
        print(f"secret scan: git failed: {first_line}", file=out)
        return 1

    files = [p for p in result.stdout.decode("utf-8", "surrogateescape").split("\0") if p]

    # Scan each file
    leaks: list[tuple[str, str]] = []
    for fpath in files:
        abs_path = cwd / fpath
        try:
            if all_mode:
                text = abs_path.read_text(encoding="utf-8", errors="replace")
            else:
                # Staged files: use git show to get staged content
                result = subprocess.run(
                    ["git", "show", f":{fpath}"],
                    cwd=cwd, capture_output=True, check=True
                )
                text = result.stdout.decode("utf-8", errors="replace")

            file_leaks = find_leaks(text, blocked)
            for label in file_leaks:
                leaks.append((fpath, label))
        except (OSError, subprocess.CalledProcessError):
            # Report unreadable files as problems
            leaks.append((fpath, "unreadable"))

    # Output results
    for path, label in leaks:
        print(f"{path}: {label}", file=out)

    if leaks:
        print(f"secret scan: {len(leaks)} problem(s); commit blocked", file=out)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
