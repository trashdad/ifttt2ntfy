"""Command-line interface: render and send."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Callable, Mapping, Sequence, TextIO

from ntfy_pathway.admin import AdminError
from ntfy_pathway.config import ConfigError, load_settings, read_token
from ntfy_pathway.pathway import load_pathway, render
from ntfy_pathway.publish import PublishError, send

WARNING = "warning: output contains a secret token; do not commit or paste it anywhere public"


def _make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ntfy_pathway", description=__doc__)
    parser.add_argument("--env", default=".env", metavar="PATH", help="env file (default .env)")
    parser.add_argument("--root", default=".", metavar="DIR", help="project root (default .)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_send = sub.add_parser("send", help="publish a message to an ntfy topic")
    p_send.add_argument("topic")
    p_send.add_argument("message")
    p_send.add_argument("--title")
    p_send.add_argument("--click")
    p_send.add_argument("--priority", type=int)
    p_send.add_argument("--tags", help="comma-separated tags")
    p_send.add_argument("--email")
    p_send.add_argument("--as", dest="as_user", help="token owner user (default: ifttt user)")

    p_render = sub.add_parser("render", help="render a pathway to IFTTT applet JSON")
    p_render.add_argument("pathway", metavar="PATHWAY")
    p_render.add_argument("--out", help="write JSON to FILE instead of stdout")
    return parser


def cmd_send(args: argparse.Namespace, settings, *, runner, opener) -> int:
    token = read_token(settings, args.as_user or settings.ifttt_user)
    tags = args.tags.split(",") if args.tags is not None else None
    reply = send(settings, args.topic, args.message, token=token,
                 title=args.title, click=args.click, priority=args.priority,
                 tags=tags, email=args.email, opener=opener)
    print(f"sent {reply['id']}", file=args._stdout)
    return 0


def cmd_render(args: argparse.Namespace, settings, *, runner, opener) -> int:
    pathway = load_pathway(Path(args.pathway))
    token = read_token(settings, pathway.publisher or settings.ifttt_user)
    data = render(pathway, settings, token)
    text = json.dumps(data, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        print(text, file=args._stdout)
    print(WARNING, file=args._stderr)
    return 0


_COMMANDS = {"send": cmd_send, "render": cmd_render}


def main(argv: Sequence[str] | None = None, *,
         runner: Callable = subprocess.run,
         opener: Callable = urllib.request.urlopen,
         stdout: TextIO = sys.stdout,
         stderr: TextIO = sys.stderr,
         environ: Mapping[str, str] | None = None) -> int:
    parser = _make_parser()
    args = parser.parse_args(argv)
    args._stdout = stdout
    args._stderr = stderr
    try:
        settings = load_settings(Path(args.env), environ)
    except (ConfigError, ValueError) as e:
        print(f"error: {e}", file=stderr)
        return 2
    try:
        return _COMMANDS[args.command](args, settings, runner=runner, opener=opener)
    except ConfigError as e:
        print(f"error: {e}", file=stderr)
        return 2
    except ValueError as e:
        print(f"error: {e}", file=stderr)
        return 2
    except FileNotFoundError as e:
        print(f"error: {e}", file=stderr)
        return 2
    except AdminError as e:
        print(f"error: {e}", file=stderr)
        return 1
    except PublishError as e:
        print(f"error: {e}", file=stderr)
        return 1
