"""Command-line interface: render, send, provision and selftest."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Callable, Mapping, Sequence, TextIO

from ntfy_pathway.admin import AdminError, provision
from ntfy_pathway.config import ConfigError, load_settings, merged_env, read_token
from ntfy_pathway.pathway import HOSTILE_SAMPLE, fill, load_pathway, render
from ntfy_pathway.publish import PublishError, post_raw, send
from ntfy_pathway.dash_server import build_app, check_bind, serve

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

    p_provision = sub.add_parser("provision", help="provision a scoped ntfy user")
    p_provision.add_argument("user")
    p_provision.add_argument("--prefix", required=True)
    p_provision.add_argument("--read", action="store_true", help="grant read-only access")
    p_provision.add_argument("--rotate", action="store_true", help="replace token or rotate password")

    p_selftest = sub.add_parser("selftest", help="publish a hostile-titled test message via a pathway")
    p_selftest.add_argument("pathway", metavar="PATHWAY")

    sub.add_parser("serve", help="start the dashboard HTTP server")
    return parser


def cmd_send(args: argparse.Namespace, settings, *, runner, opener, environ) -> int:
    token = read_token(settings, args.as_user or settings.ifttt_user)
    tags = args.tags.split(",") if args.tags is not None else None
    reply = send(settings, args.topic, args.message, token=token,
                 title=args.title, click=args.click, priority=args.priority,
                 tags=tags, email=args.email, opener=opener)
    print(f"sent {reply['id']}", file=args._stdout)
    return 0


def cmd_render(args: argparse.Namespace, settings, *, runner, opener, environ) -> int:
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


def cmd_provision(args: argparse.Namespace, settings, *, runner, opener, environ) -> int:
    result = provision(settings, args.user, args.prefix, read=args.read, rotate=args.rotate,
                       runner=runner)
    if args.read:
        if result.password is not None:
            print(f"user {result.user}: {result.permission} on {result.pattern}; "
                  f"password (shown once): {result.password}", file=args._stdout)
        else:
            print(f"user {result.user}: {result.permission} on {result.pattern}; "
                  "password unchanged (use --rotate for a new one)", file=args._stdout)
    else:
        print(f"user {result.user}: {result.permission} on {result.pattern}; "
              f"token saved to {result.token_path}", file=args._stdout)
    return 0


def cmd_selftest(args: argparse.Namespace, settings, *, runner, opener, environ) -> int:
    pathway = load_pathway(Path(args.pathway))
    token = read_token(settings, pathway.publisher or settings.ifttt_user)
    data = render(pathway, settings, token)
    fields = data["action"]["fields"]
    url = fill(fields["url"], HOSTILE_SAMPLE)
    headers = {}
    for line in fill(fields["additional_headers"], HOSTILE_SAMPLE).split("\n"):
        k, _, v = line.partition(": ")
        headers[k] = v
    body = fill(fields["body"], HOSTILE_SAMPLE)
    reply = post_raw(url, body, headers, opener=opener)

    checks: list[tuple[str, object, object]] = [
        ("title", HOSTILE_SAMPLE["Title"], reply.get("title")),
        ("click", HOSTILE_SAMPLE["PostURL"], reply.get("click")),
    ]
    actions = reply.get("actions") or []
    if len(actions) != 2:
        checks.append(("actions", 2, len(actions)))
    elif not actions[1].get("url", "").endswith("?to=" + HOSTILE_SAMPLE["Author"]):
        checks.append(("actions", f"*?to={HOSTILE_SAMPLE['Author']}", actions[1].get("url", "")))
    for field, expected, got in checks:
        if expected != got:
            print(f"MISMATCH: {field}: expected {expected} got {got}", file=args._stdout)
            return 1
    print(f"OK: ntfy accepted the hostile title (message {reply.get('id')})", file=args._stdout)
    return 0


def cmd_serve(args: argparse.Namespace, settings, *, runner, opener, environ) -> int:
    env_path = Path(args.env)
    root = Path(args.root)

    # Build the app
    app = build_app(env_path, root, environ)

    # Check bind and get port from merged environment
    env = merged_env(env_path, environ)
    bind = check_bind(env.get("DASHBOARD_BIND") or "127.0.0.1", env)
    port = int(env.get("DASHBOARD_PORT") or 7777)

    print(f"dashboard listening on http://{bind}:{port}", file=args._stdout)
    serve(app, bind, port)
    return 0


_COMMANDS = {"send": cmd_send, "render": cmd_render,
             "provision": cmd_provision, "selftest": cmd_selftest, "serve": cmd_serve}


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
        return _COMMANDS[args.command](args, settings, runner=runner, opener=opener, environ=environ)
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
