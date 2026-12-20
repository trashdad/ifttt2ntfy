"""Command-line interface: render, send, provision, selftest, queue and state."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Callable, Mapping, Sequence, TextIO

from ntfy_pathway.admin import AdminError, provision
from ntfy_pathway.catalog import private_dir
from ntfy_pathway.config import ConfigError, load_settings, merged_env, read_token
from ntfy_pathway.pathway import HOSTILE_SAMPLE, NAME_RE, fill, load_pathway, render
from ntfy_pathway.publish import PublishError, post_raw, send
from ntfy_pathway.queue_client import DashboardError, api, format_job
from ntfy_pathway.state import load_state, update_entry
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

    p_queue = sub.add_parser("queue", help="list, inspect and finish dashboard queue jobs")
    q_sub = p_queue.add_subparsers(dest="queue_command", required=True)
    q_list = q_sub.add_parser("list", help="list queue jobs")
    q_list.add_argument("--all", action="store_true", help="list jobs of every status")
    q_show = q_sub.add_parser("show", help="print one job as JSON")
    q_show.add_argument("id", metavar="ID")
    q_save = q_sub.add_parser("save-pathway", help="save a create job's TOML as a private pathway")
    q_save.add_argument("id", metavar="ID")
    q_done = q_sub.add_parser("done", help="mark a job done or failed")
    q_done.add_argument("id", metavar="ID")
    q_done.add_argument("--failed", action="store_true", help="mark the job failed instead of done")
    q_done.add_argument("--result", default="", help="result text")
    q_done.add_argument("--applet-id", dest="applet_id", default="", help="IFTTT applet id")
    q_done.add_argument("--applet-url", dest="applet_url", default="", help="IFTTT applet URL")

    p_state = sub.add_parser("state", help="show and update the local pathway state")
    s_sub = p_state.add_subparsers(dest="state_command", required=True)
    s_sub.add_parser("show", help="print the state file as JSON")
    s_set = s_sub.add_parser("set", help="update one pathway's state entry")
    s_set.add_argument("name", metavar="NAME")
    s_set.add_argument("--applet-id", dest="applet_id", help="IFTTT applet id")
    s_set.add_argument("--applet-url", dest="applet_url", help="IFTTT applet URL")
    s_set.add_argument("--ifttt", help="IFTTT state value")
    s_set.add_argument("--ntfy", help="ntfy state value")
    s_set.add_argument("--weekly", type=int, help="weekly match count")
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
    actions = reply.get("actions")
    if not isinstance(actions, list) or len(actions) != 1 or not isinstance(actions[0], dict):
        checks.append(("actions", "one Open post action", "invalid or missing actions"))
    else:
        action = actions[0]
        checks.extend([
            ("actions.action", "view", action.get("action")),
            ("actions.label", "Open post", action.get("label")),
            ("actions.url", HOSTILE_SAMPLE["PostURL"], action.get("url")),
        ])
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

    def ready() -> None:
        print(f"dashboard listening on http://{bind}:{port}", file=args._stdout, flush=True)

    serve(app, bind, port, ready=ready)
    return 0


def _find_job(env: Mapping[str, str], job_id: str, *, opener) -> dict:
    """Return the job with this id from the dashboard's queue; ValueError when absent."""
    reply = api(env, "GET", "/api/queue?status=all", opener=opener)
    for job in reply.get("jobs", []):
        if job.get("id") == job_id:
            return job
    raise ValueError(f"no job {job_id}")


def _queue_list(args: argparse.Namespace, env, *, opener) -> int:
    """queue list: one formatted line per job, or 'queue is empty'."""
    status = "all" if args.all else "pending"
    reply = api(env, "GET", "/api/queue?status=" + status, opener=opener)
    jobs = reply.get("jobs", [])
    if not jobs:
        print("queue is empty", file=args._stdout)
        return 0
    for job in jobs:
        print(format_job(job), file=args._stdout)
    return 0


def _queue_show(args: argparse.Namespace, env, *, opener) -> int:
    """queue show: print one job as JSON."""
    job = _find_job(env, args.id, opener=opener)
    print(json.dumps(job, indent=2, ensure_ascii=False), file=args._stdout)
    return 0


def _queue_save_pathway(args: argparse.Namespace, env, *, opener) -> int:
    """queue save-pathway: write a create job's TOML into the private pathways directory."""
    job = _find_job(env, args.id, opener=opener)
    if job.get("kind") != "ifttt_create":
        raise ValueError(f"job {args.id} is not an ifttt_create job")
    pathway = job.get("pathway", "") or ""
    if not re.fullmatch(NAME_RE, pathway):
        raise ValueError(f"pathway: {pathway!r} must match {NAME_RE!r}")
    toml = job.get("payload", {}).get("toml")
    if not isinstance(toml, str) or not toml:
        raise ValueError(f"job {args.id} has no pathway TOML payload")
    directory = private_dir(Path(args.root))
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{pathway}.toml"
    path.write_text(toml, encoding="utf-8")
    print(str(path), file=args._stdout)
    return 0


def _queue_done(args: argparse.Namespace, env, *, opener) -> int:
    """queue done: POST the finish to the dashboard and report the new status."""
    status = "failed" if args.failed else "done"
    api(env, "POST", "/api/queue/" + args.id + "/done",
        {"status": status, "result": args.result,
         "applet_id": args.applet_id, "applet_url": args.applet_url},
        opener=opener)
    print(f"{args.id} {status}", file=args._stdout)
    return 0


def cmd_queue(args: argparse.Namespace, settings, *, runner, opener, environ) -> int:
    env = merged_env(Path(args.env), environ)
    return {"list": _queue_list, "show": _queue_show,
            "save-pathway": _queue_save_pathway, "done": _queue_done}[args.queue_command](
                args, env, opener=opener)


def cmd_state(args: argparse.Namespace, settings, *, runner, opener, environ) -> int:
    return {"show": cmd_state_show, "set": cmd_state_set}[args.state_command](
        args, settings, runner=runner, opener=opener, environ=environ)


def _state_path(args: argparse.Namespace) -> Path:
    return Path(args.root) / "state" / "pathways.json"


def cmd_state_show(args: argparse.Namespace, settings, *, runner, opener, environ) -> int:
    """state show: print the state file as JSON."""
    print(json.dumps(load_state(_state_path(args)), indent=2, sort_keys=True), file=args._stdout)
    return 0


def cmd_state_set(args: argparse.Namespace, settings, *, runner, opener, environ) -> int:
    """state set: apply the given options to one pathway's entry."""
    changes: dict[str, object] = {}
    if args.applet_id is not None:
        changes["applet_id"] = args.applet_id
    if args.applet_url is not None:
        changes["applet_url"] = args.applet_url
    if args.ifttt is not None:
        changes["ifttt"] = args.ifttt
    if args.ntfy is not None:
        changes["ntfy"] = args.ntfy
    if args.weekly is not None:
        changes["weekly_matches"] = args.weekly
    update_entry(_state_path(args), args.name, **changes)
    print(f"{args.name} updated", file=args._stdout)
    return 0


_COMMANDS = {"send": cmd_send, "render": cmd_render,
             "provision": cmd_provision, "selftest": cmd_selftest, "serve": cmd_serve,
             "queue": cmd_queue, "state": cmd_state}


def _dispatch(args: argparse.Namespace) -> Callable:
    return _COMMANDS[args.command]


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
        return _dispatch(args)(args, settings, runner=runner, opener=opener, environ=environ)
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
    except DashboardError as e:
        print(f"error: {e}", file=stderr)
        return 1
