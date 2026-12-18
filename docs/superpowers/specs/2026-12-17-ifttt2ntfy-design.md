# ifttt2ntfy — design

Date: 2026-12-17 · Status: approved 2026-12-17

## Intent

Get new Reddit posts that IFTTT sees onto the owner's phone (and optionally email) through their
self-hosted ntfy server, as fast as IFTTT allows. First job: used **RTX 3060 12GB** listings on
r/hardwareswap and similar swap subreddits, so the owner can open the post and message the seller
before anyone else.

Second, the repo is a **reusable kit** any agent, bot or script (not just Claude) can use to set up a
new "pathway" into ntfy: get a scoped ntfy credential and topic, then either publish directly or
have IFTTT publish for it.

## Goals

- A new matching post reaches the phone within IFTTT's polling window (Pro plan: ~5 minutes).
- Spend IFTTT credits only on likely matches: the keyword filter lives in the IFTTT trigger's
  search field, never downstream. (Reddit trigger + webhook action = 35 credits per run; 20k/month.)
- One command sets up the ntfy side of a pathway; one command renders the exact IFTTT applet
  settings; any HTTP client can publish once it has a token.
- Clear instructions to receive alerts on Android, iPhone, web, and email.

## Non-goals

- No always-on service. Nothing runs between IFTTT and ntfy.
- No parsing of the post (price, have/want side), no de-duplication.
- No direct Reddit polling (Reddit blocks unauthenticated access from the home network; would need
  an API app). Possible later, out of scope now.

## Anti-goals (failure even if it "works")

- Any secret or identifying detail lands in this **public** repo: the ntfy domain, tokens,
  passwords, email addresses, IFTTT keys, existing account names (admin, other integrations),
  host names, internal IPs. New generic account names this kit creates (`ifttt`, `phone`) are
  defaults that `.env` can override.
- A malformed post title (quotes, `&`, emoji) makes ntfy reject the request so the alert is
  silently lost.
- An unfiltered trigger burns the month's IFTTT credits in days.

## Constraints

- ntfy runs in Docker on a home server; auth is deny-all. House convention: one non-admin ntfy
  user per integration, write-only on its own topic prefix, with a non-expiring token. Admin
  commands run as `docker exec <container> ntfy user|access|token ...` over SSH.
- The server is publicly reachable at its base URL, has SMTP configured (so ntfy can send email),
  and has an upstream base URL set (so iPhones get instant push).
- All host names, URLs, SSH targets and secrets come from a git-ignored `.env`; the repo carries
  only `.env.example` with placeholders.
- IFTTT applets are created through Claude's IFTTT connector, or by hand in the IFTTT web UI from
  the same rendered settings. Every other step must be doable by any worker without Claude.
- Python 3.11+ standard library only (runs on the Windows dev box and on the always-on Linux server (Ubuntu 24.04)).

## Approaches considered

- **A. IFTTT publishes straight to ntfy (chosen).** The applet's "Make a web request" action posts
  the finished notification to ntfy. No server to run. Trade-off accepted: the only filter is
  Reddit search, so "[W] 3060" (wanted) posts will also alert; no dedupe or price extraction.
- **B. ntfy inbox topic + small router service on the Linux server.** Smarter filtering ([H]-side only,
  dedupe, price), but one more service to run. Not chosen; A can grow into B later because the
  ntfy side is the same.
- **C. Public webhook relay** — same as B plus a new public hostname; more exposure, no gain.
- **D. Poll Reddit directly** — fastest, but needs a Reddit API app and departs from IFTTT.

## Design

### Pieces

1. **`ntfy_pathway.py` CLI** (stdlib only), configured from `.env`:
   - `provision <user> --prefix <p>` — ensure an ntfy user exists (random password, never
     printed), grant **write-only** on `<p>-*`, create a token, save it to git-ignored
     `secrets/<user>.env`. Idempotent; reuses a stored token unless `--rotate`.
   - `provision <user> --prefix <p> --read` — same, but **read-only** with a generated password
     printed once (for phones / web app login).
   - `send <topic> <message> [--title --click --priority --tags --email --as <user>]` — publish
     with a stored token. What bots and scripts call (or they use curl; examples in docs).
   - `render <pathway.toml>` — print the IFTTT applet spec (trigger fields + webhook fields) as
     JSON with secrets filled in from `.env`/`secrets/`. Output is for Claude's `create_applet`
     or for pasting into the IFTTT web UI; never written inside the repo except git-ignored `out/`.
   - `selftest <pathway.toml>` — fill the rendered request with hostile sample data (quotes, `&`,
     `#`, emoji, brackets) the way IFTTT would, publish it to ntfy, and report the result.
2. **Pathway files** `pathways/*.toml` (committed, no secrets): name, topic, subreddits, search
   query, priority, tags, email on/off.
3. **First pathway** `pathways/gpu-3060.toml`:
   - Trigger: Reddit "Any new post in subreddit", subreddits `hardwareswap+homelabsales`
     (each name verified to exist before use; IFTTT silently skips unknown ones), search
     `title:(3060 OR rtx3060) NOT title:ti`, NSFW and media type at their "any" defaults.
   - Topic `ift-gpu-3060`, priority 5 (max), published by ntfy user `ifttt` (write-only `ift-*`).
4. **Docs**: `README.md` (a full, illustrated guide for the owner as an ntfy newcomer: how ntfy works,
   diagrams of the chain and of one alert's journey, step-by-step setup, day-to-day changes,
   troubleshooting, security, glossary), `AGENTS.md` (how any agent, bot or
   script adds a pathway or publishes; read by Codex and most coding agents), `docs/RECEIVING.md`
   (phone/web/email setup).
5. **Secret guard**: `.gitignore` (`.env`, `secrets/`, `out/`) and a `.githooks/pre-commit`
   scan that blocks staged text matching ntfy tokens (`tk_…`) or any value from `.env`.

### The request IFTTT sends (fails soft)

Untrusted text (the post title) goes only in a URL query parameter, wrapped in IFTTT's
`<<<…>>>` escaping, never inside a JSON body. If escaping ever misbehaves, the title is mangled
but the alert still arrives. The body is plain text built from safe fields.

- URL: `<base>/ift-gpu-3060?title=<<<{{Title}}>>>&click={{PostURL}}&priority=5&tags=rotating_light&actions=<pre-encoded: view "Open post" {{PostURL}}; view "Message seller" reddit compose to {{Author}}>`
- Method POST, content type `text/plain`
- Headers: `Authorization: Bearer <ifttt token>`, plus `Email: <address>` when email is on
- Body: `u/{{Author}} · r/{{Subreddit}}` and the post URL

What lands on the phone:

```
🚨 [USA-TX] [H] EVGA RTX 3060 12GB XC [W] PayPal, Local Cash
u/someseller · r/hardwareswap
[ Open post ]  [ Message seller ]
```

Tap opens the post (r/hardwareswap requires commenting on the thread before you PM).
Fallback, decided by testing: if IFTTT's URL escaping is wrong, move the title to a
`Title:` header.

### Receiving

A read-only ntfy user (`phone`, read on `ift-*`) for the phone and web app, instead of the admin
login. `docs/RECEIVING.md` covers Android (instant delivery, battery optimisation off, max-priority
channel allowed through Do Not Disturb), iPhone (server already wakes iOS via upstream), the web
app, and email (per-message, via the server's SMTP; ntfy's default limit is a burst of 16 then one
per hour per sender).

## Verification

- Unit tests (stdlib `unittest`) for render, encoding, provisioning commands and the secret guard.
- `selftest` against the live server with hostile titles.
- One IFTTT test run of the webhook action with a hostile title before turning the applet on.
- After a day live: check the IFTTT activity feed for run count, credits spent and false
  positives; adjust the search query.

## Left to the builder

- Exact module layout and test structure.
- Wording of docs, as long as no secrets appear.
- Whether `render` pre-encodes the `actions` value or puts actions in a header (whichever the
  selftest proves works).
- Installing the CLI on the Linux server (clone + copy `.env`; check SSH from there to the ntfy host)
  is an optional final task.

## Addendum 2026-12-18: dashboard, setup UX, efficiency

Status: requested by the owner 2026-12-18. Where this addendum and the text above disagree, the addendum wins.

### Intent

1. Spend as few LLM tokens and IFTTT credits as possible, in building and in daily use.
2. Make setup and day-to-day changes something the owner can do from a web page, without knowing ntfy.
3. Explain every piece of the chain step by step, with diagrams.
4. Get outgoing email working (the ntfy container's SMTP address has no port, so no email has ever been sent).

### What changes in the design above

- "No always-on service" still holds for the alert path: nothing runs between IFTTT and ntfy. The dashboard is a separate, optional process; alerts keep flowing when it is down.
- `docs/RECEIVING.md` is replaced by six guides in `docs/guide/` (ntfy concepts, IFTTT, phone, web, email, dashboard). The README stays the full illustrated guide.
- New git-ignored folders: `state/` (applet IDs and on/off state in `state/pathways.json`, dashboard-added searches in `state/pathways/*.toml`, the job queue in `state/queue.jsonl`) and `local/` (orchestration notes that would reveal infrastructure). Committed `pathways/*.toml` hold no local state.
- New `.env` keys: `NTFY_ADMIN_TOPIC`, `DASHBOARD_BIND`, `DASHBOARD_PORT`, `DASHBOARD_TOKEN`, `DASHBOARD_URL`, `NTFY_HOST_ADMIN_URL`, `IFTTT_MONTHLY_BUDGET`.
- New CLI commands: `serve`, `queue list|show|save-pathway|done`, `state show|set`.

### Dashboard

A stdlib `http.server` process, `python -m ntfy_pathway serve`, on the always-on Linux server, port 7777. Server-rendered HTML forms, no inline JavaScript; Mermaid from a CDN on the help page only. The web core is a pure function `handle(app, request) -> response`, so every route is unit-tested without sockets.

**Pages**

| Page | Purpose |
|------|---------|
| Searches (`/`) | Every search in effect: subreddits, query, topic, status, estimated credits a month, links to the applet and a Reddit preview; Deactivate / Reactivate; a free test alert |
| Add search (`/new`) | Three steps: form → count last week's matches on a Reddit preview → credit estimate and confirm |
| Queue (`/queue`) | Prompt box for plain-words requests; list of jobs; "Mark done" and "Cancel" |
| Setup (`/setup`) | Quick links; every `.env` setting with masked value, status and explanation; a check of the ntfy container's settings (with an SMTP diagnosis); "Send test email" |
| Help (`/help`) | Diagrams of the chain, of Deactivate, and of a search's states |

**API (for the orchestrator):** `GET /api/queue?status=pending|all`, `POST /api/queue/<id>/done` (JSON: status `done`/`failed`, result, applet id and URL), `GET /api/health`. The CLI's `queue` commands wrap these, so processing the queue is one short command per job.

**Security.** Binds to `DASHBOARD_BIND` (default loopback; refuses all-interfaces unless explicitly overridden), intended for a VPN or LAN address. Pages need a session cookie obtained with `DASHBOARD_TOKEN` (at least 24 characters, compared in constant time; HttpOnly, SameSite=Strict cookie; 12-hour sessions in memory). Every POST needs the session's CSRF token. `/api/*` takes the token as a bearer header; a bearer token alone does not open pages. Deactivate, Reactivate and Add search show a confirmation page before acting. Secret values are shown only as "set (N chars)", private ones (addresses, hosts, emails) as a masked stub. Response headers forbid framing and inline scripts. Names used in admin commands are validated against strict patterns before any SSH call. The transport is plain HTTP, which is why the bind address should be the VPN one.

**Queue.** A JSONL file, one job per line: id, created, kind (`ifttt_disable`, `ifttt_enable`, `ifttt_create`, `prompt`), search, text, payload, status (`pending`, `done`, `failed`, `cancelled`), result. The prompt box only stores text; nothing in the kit executes it. When something is queued, a note is published to `NTFY_ADMIN_TOPIC` (if set) so the owner knows to say "process the dashboard queue". `AGENTS.md` holds the exact recipe. The owner can also settle any IFTTT job by hand and press "Mark done", which needs no LLM at all.

**Deactivate** (works with Claude offline):
1. At once, over the existing SSH + `docker exec` path: `ntfy access <writer> <topic> deny`. An exact-topic rule outranks the `ift-*` rule, so only this search is blocked; alerts stop immediately.
2. A job `ifttt_disable` (carrying the applet id and link) is queued. Until it is done, IFTTT still runs the applet and spends credits; the page says so plainly.
3. The page shows a direct link to the applet on ifttt.com for a one-click manual disable.
If SSH fails, the job is still queued and the page reports the failure.

**Reactivate:** `ntfy access --reset <writer> <topic>` removes the block at once. If the applet had been disabled, a job `ifttt_enable` is queued; if the disable job was still pending it is simply cancelled (no IFTTT call needed in either direction). The same cancelling applies the other way round. `--reset` is never run without both a validated user and an exact topic.

**Add search.** The topic is always `ift-<name>`, which the existing writer and reader users already cover, so no ntfy user, rule or token is created. An empty search query is refused. The owner must enter last week's match count from the Reddit preview; the page shows `count × 1505 // 10` credits a month and warns when the total passes `IFTTT_MONTHLY_BUDGET`. On confirm the search is saved in git-ignored `state/pathways/` (private by default; the repo is public), and a job `ifttt_create` carrying the pathway file is queued. When the orchestrator reports the new applet, state records its id and link. If the search was deactivated while waiting, a disable job is queued automatically.

### Email

Owner-facing guide `docs/guide/05-email.md`: what the four SMTP settings mean, that the address must be `host:port` (587), getting an app password, the From-address rule, changing the container's variables (Unraid web UI or Compose), testing, and a table of failure messages. The dashboard's server check reads the container's environment over SSH and reports problems such as "has no port" without showing values; "Send test email" publishes with the email parameter. ntfy sends mail in the background, so a bad setting cannot be detected from the publish reply; the guide and the page say where to look. The fix itself is an owner step.

### Efficiency decisions

- **Credits.** The trigger's search field stays the only filter, and is now enforced in three places (loader, form, recipe). Every test path goes straight to ntfy (0 credits); the single paid check is the escaping proof (20 credits, at most twice). Searches are counted before their applet exists. Deactivation ends in a disabled applet, not only a blocked topic. IFTTT's per-run notifications are off.
- **Tokens.** A small local model does all coding and doc writing from self-contained task cards (one module plus its test file, about 150 lines); Claude does the four IFTTT tasks and three QA gates. Queue jobs are structured so each costs one connector call and one CLI command. Manual "Mark done" lets the owner avoid Claude entirely for on/off changes.

### What changed in the plan

- 11 tasks became 49 micro-tasks (T01–T49), each marked `local-model`, `owner` or `claude-ifttt`; the first alert needs only T01–T21.
- New: dashboard (T23–T41), guides (T13–T17, T42–T45), dashboard rollout, SMTP fix and drill (T46–T49).
- Fixes to the original plan: output is forced to UTF-8 (the applet name contains `→`, which crashed piped output on Windows); the secret scan ignores placeholder and loopback values (an unedited `.env` no longer blocks every commit) and also guards the dashboard token and addresses; SSH calls time out instead of hanging; pathway names are validated; the CLI takes an injectable environment so tests do not read the machine's variables; test fragments became complete test files with a fixed `tests/helpers.py`.
