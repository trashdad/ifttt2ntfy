"""Catalog of committed and private search pathways."""
from __future__ import annotations

import json
import tomllib
from dataclasses import fields
from pathlib import Path

from ntfy_pathway.pathway import Pathway, load_pathway, validate_pathway


def private_dir(root: Path) -> Path:
    return root / "state" / "pathways"


def _load_or_none(path: Path) -> Pathway | None:
    try:
        return load_pathway(path)
    except (ValueError, tomllib.TOMLDecodeError, KeyError):
        return None


def list_pathways(root: Path) -> list[Pathway]:
    """Every *.toml in root/pathways and private_dir(root), sorted by name.

    On the same name the committed one wins.  A file that fails to load is skipped.
    """
    found: dict[str, Pathway] = {}
    for directory in (root / "pathways", private_dir(root)):
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.toml")):
            p = _load_or_none(path)
            if p is None:
                continue
            if p.name not in found or directory == root / "pathways":
                found[p.name] = p
    return sorted(found.values(), key=lambda p: p.name)


def find_pathway(root: Path, name: str) -> Pathway:
    for p in list_pathways(root):
        if p.name == name:
            return p
    raise KeyError(name)


def pathway_to_toml(p: Pathway) -> str:
    """One `key = value` line per field in dataclass order."""
    lines = []
    for f in fields(p):
        value = getattr(p, f.name)
        if f.name == "publisher" and value is None:
            continue
        if isinstance(value, bool):
            lines.append(f"{f.name} = {'true' if value else 'false'}")
        elif isinstance(value, str):
            lines.append(f"{f.name} = {json.dumps(value, ensure_ascii=False)}")
        elif isinstance(value, (list, tuple)):
            lines.append(f"{f.name} = {json.dumps(list(value), ensure_ascii=False)}")
        else:
            lines.append(f"{f.name} = {json.dumps(value)}")
    return "\n".join(lines) + "\n"


def save_private(root: Path, p: Pathway) -> Path:
    """Validate and write private_dir(root)/<name>.toml."""
    validate_pathway(p)
    directory = private_dir(root)
    # Check the name before creating the directory, so a refused save leaves
    # no private_dir behind.
    try:
        find_pathway(root, p.name)
    except KeyError:
        pass
    else:
        raise ValueError(f"name: a search called {p.name} already exists")
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{p.name}.toml"
    path.write_text(pathway_to_toml(p), encoding="utf-8")
    return path
