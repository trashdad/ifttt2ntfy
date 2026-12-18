# The dashboard

The dashboard is a small web page that runs on the same always-on Linux server as everything else, on port 7777. Only devices on your VPN or home network can reach it, and only with a password (the dashboard token). It shows every setting of this kit with its value hidden, lists your searches, switches one off or on, adds a new search, and takes change requests in plain words. It cannot change IFTTT itself; it writes a job to a queue instead, and the orchestrator or you do the changing.

## What it is

The dashboard is a small web page on your always-on Linux server, port 7777, reachable only from your VPN or home network and only with a password (the dashboard token).

It can:

- show every setting, with secret values hidden
- list your searches, with their status and estimated credit use
- switch one off or on
- add a new search
- take change requests in plain words

What it cannot do is change IFTTT itself: it has no login at IFTTT. It writes a job to a queue instead, and the orchestrator (or you) does the changing.

## Install it on the Linux server

Do these steps on the server itself. The service file expects the kit at `~/ifttt2ntfy`. If you followed the README setup on this same machine in `~/ifttt2ntfy`, skip steps 1 and 2: the kit, `.env`, `secrets/` and `state/` are already there. `state/` exists once you have recorded the applet (the last step of [Connect Reddit to ntfy](../../README.md#connect-reddit-to-ntfy) in the README).

1. Get the kit:

   ```
   git clone <repo address> ~/ifttt2ntfy && cd ~/ifttt2ntfy && git config core.hooksPath .githooks
   ```

   What you should see: the kit is in `~/ifttt2ntfy`.

2. Copy the private files from the computer that already has them. From that computer:

   ```
   scp .env user@linux-server:ifttt2ntfy/
   scp -r secrets state user@linux-server:ifttt2ntfy/
   ```

   Then on the server:

   ```
   cd ~/ifttt2ntfy && chmod 600 .env secrets/*
   ```

   What you should see: `.env`, `secrets/` and `state/` are in `~/ifttt2ntfy` and only your user can read them.

3. Make a token:

   ```
   python3 -c "import secrets; print(secrets.token_urlsafe(24))"
   ```

   Put it in the server's `.env` as `DASHBOARD_TOKEN=` and store it in your password manager.

4. Set `DASHBOARD_BIND=` to the server's VPN address (for a tailnet: `tailscale ip -4`) or its home-network address (`hostname -I`). Never `0.0.0.0`.

5. Give the server its own SSH key for the ntfy host:

   ```
   ssh-keygen -t ed25519 -f ~/.ssh/ntfy_admin -N ""
   ```

   Add the `.pub` line to the ntfy host's authorized keys, add a `Host` entry in `~/.ssh/config` naming that key, then check:

   ```
   ssh root@ntfy-host docker exec ntfy ntfy user list
   ```

   What you should see: the user list, without asking for a password.

6. Run the tests:

   ```
   python3 -m unittest discover -s tests -t .
   ```

   What you should see: `OK`.

7. Install the service (a systemd user unit; `%h` is the home folder):

   ```
   mkdir -p ~/.config/systemd/user && cp deploy/ifttt2ntfy-dashboard.service ~/.config/systemd/user/
   systemctl --user daemon-reload
   systemctl --user enable --now ifttt2ntfy-dashboard
   loginctl enable-linger $USER
   ```

   `loginctl enable-linger $USER` is what makes it run without you logged in.

8. Check it:

   ```
   systemctl --user status ifttt2ntfy-dashboard
   ```

   What you should see: `active (running)` and the log line `dashboard listening on http://…:7777`.

9. On your phone or computer, open `http://<server address>:7777` and enter the [token from step 3](#install-it-on-the-linux-server). If you forget it, the login page shows a command you can run to print it. Keep the output private.

## The pages

Five pages, all behind the token. The navigation bar at the top reaches all of them, and **Log out** ends the session.

### Searches

The home page. One row per search: name and description, subreddits, query, topic, status badge, credits a month, and two links (Open applet, Preview on Reddit). Below the table: the total credit estimate against the monthly budget, the number of jobs waiting, and a link to add a search.

```
Searches  Add search  Queue  Setup  Help                  [ Log out ]

Searches
Name           gpu-3060
               Used RTX 3060 12GB listings on swap subreddits
Subreddits     hardwareswap, homelabsales
Query          title:(3060 OR rtx3060) NOT title:ti
Topic          ift-gpu-3060
Status         Active
Credits/month  1505
Links          Preview on Reddit · Open applet
Actions        [ Deactivate ]  [ Send test alert (free) ]

Estimated monthly credits: 1505 / 8000
0 pending jobs. View queue
Add a search
```

The buttons:

- **Deactivate** — switch this search off; shows a confirmation page first (see below). While a search is off the button says **Reactivate**.
- **Send test alert (free)** — publishes a test message to the search's topic. No IFTTT credits are used. Use it to check that the phone still gets alerts.

### Add search

The three-step form that creates a new search: the form itself, the Reddit preview and count step, then the credit estimate and confirmation. See "Add a search" below.

### Queue

Two things on one page. A text box at the top: type a change request in plain words and press **Queue this request** — it is stored for the orchestrator to read; nothing is run from this box. Below it, a table of every job, newest first, with the job's kind, search, text preview, status and result. Pending jobs have two buttons:

- **Mark done** — the work is already finished (for example you switched the applet off yourself); the job is closed and the search's status is updated to match.
- **Cancel** — drop the job; nothing will be done for it.

### Setup

The settings page. Four sections:

- **Quick links** — the ntfy web app, IFTTT's applets and activity pages, and (if `NTFY_HOST_ADMIN_URL` is set) the admin page of the machine that runs the ntfy container.
- **This kit's settings (.env)** — every setting of this kit with its value masked, its status (ok / missing / optional) and what it is. Secrets show only `set (N chars)`, addresses show a masked stub. See "Settings explained" below.
- **ntfy server settings** — press **Check ntfy server settings** to fetch the container's settings over SSH and see which are set and whether the email ones are complete.
- **Email** — **Send test email** sends a test message to the `ALERT_EMAIL` address through ntfy.

### Help

The illustrated page: the chain from Reddit to your phone, what Deactivate does, the states of a search, and a link to every guide. The diagrams are drawn with Mermaid.

## Switch a search off (Deactivate)

1. On the Searches page, press **Deactivate** next to the search.
2. Read the confirmation page. It says what will happen: the ntfy server will refuse alerts for the search's topic at once, a job is queued to switch the IFTTT applet off, and until that job is done IFTTT still spends credits on matching posts. It also gives the link to switch the applet off yourself.
3. Press **Deactivate** again to confirm (or **Cancel** to go back).

```mermaid
flowchart TB
    B[You click Deactivate and confirm] --> D[Dashboard]
    D -- "1. SSH: deny topic for user ifttt" --> N[ntfy server: alerts stop now]
    D -- "2. writes job ifttt_disable" --> Q[(Queue)]
    D -- "3. optional note to topic ift-admin" --> P[Your phone]
    Q --> C{Who switches the applet off?}
    C -- "Orchestrator: process the dashboard queue" --> I[IFTTT applet off: credits stop]
    C -- "You: open the applet link, switch off, Mark done" --> I
```

Three things happen:

1. The dashboard runs `ntfy access <user> <topic> deny` over SSH, so the server refuses every message for that one topic.
2. A job `ifttt_disable` is written to the queue.
3. If `NTFY_ADMIN_TOPIC` is set, a note goes to that topic, so your phone sees it too.

The important point: **alerts stop at once, but IFTTT keeps spending credits on matching posts until the applet itself is off.** Two ways to finish:

- tell Claude "process the dashboard queue"; or
- open the applet link, switch it off on ifttt.com yourself, and press **Mark done** on the Queue page.

## Switch it back on (Reactivate)

Press **Reactivate** and confirm the same way. Then:

- the ntfy block is removed at once, so alerts flow again;
- if the applet had been switched off, a job is queued to switch it on — or you can do it yourself on ifttt.com and press **Mark done**;
- if the switch-off job was still waiting in the queue, it is simply cancelled.

Every search moves between these states:

```mermaid
stateDiagram-v2
    [*] --> waiting: search added
    waiting --> active: applet created
    active --> stopping: Deactivate
    stopping --> off: applet switched off
    stopping --> active: Reactivate, job cancelled
    off --> starting: Reactivate
    starting --> active: applet switched on
    starting --> off: Deactivate, job cancelled
```

## Add a search

Three steps, on the **Add search** page:

1. **Fill in the form.** Name (lower-case letters, digits and dashes; the topic becomes `ift-<name>`), description, subreddits, query, priority, tags, and whether to get email too. Only matching posts cost credits, so the query is the part worth care: examples `title:4070` and `title:(3060 OR rtx3060) NOT title:ti`.
2. **Count.** Press Continue and open the Reddit preview link. It shows your query in those subreddits, newest first. Count the posts from the last week and enter the number.
3. **Confirm.** The next page shows the topic, the estimated credits for this search, the total with your existing searches against the monthly budget, and a warning when you would go over. Press **Create search** to confirm.

What happens next: the search is saved privately on the server in `state/pathways/`; a job is queued for the orchestrator to create the IFTTT applet; no credits are spent until then. The search shows as *Waiting for its IFTTT applet* until the applet exists.

The phone step: open the ntfy app, tap **+**, enter the topic name `ift-<name>`, then tap **Subscribe** ([Guide 03](03-phone.md)).

## Ask for a change in plain words

The Queue page has a text box at the top. Type what you want changed and press **Queue this request**. Examples:

- `stop alerts for posts with [W] in the title`
- `email me for gpu-3060 too`

What happens: the text is stored as a job of kind `prompt`; if `NTFY_ADMIN_TOPIC` is set, a note goes to that topic; Claude reads it when you ask it to process the queue. Nothing runs by itself — the box is a note, not a command.

## Settings explained

The Setup page shows this kit's `.env` settings with their values hidden. Values are hidden on purpose: secrets show only `set (N chars)`, addresses and hosts show a masked stub, and public values (port numbers, user names) are shown as they are. The table says what each setting is and whether it is set, missing or optional.

Two buttons:

- **Check ntfy server settings** — fetches the ntfy container's own settings over SSH and lists which are set and whether the email ones are complete (see [Guide 05](05-email.md), step 1).
- **Send test email** — sends a test message to the `ALERT_EMAIL` address through ntfy.

To change a setting: edit `.env` in the kit's folder on the server, then restart the dashboard:

```
systemctl --user restart ifttt2ntfy-dashboard
```

## Safety

- **Who can reach it:** only devices on your VPN or home network. The dashboard binds to one address (`DASHBOARD_BIND`), never to all interfaces, and **never forward port 7777 on the router**.
- **The token:** the dashboard token is the password for the pages and for the queue API. At least 24 characters, compared in constant time, and stored in your password manager.
- **Log out on shared devices:** After one login, your browser stays logged in for a year, even through browser and server restarts, unless you press **Log out** or the dashboard token changes.
- **The page is plain HTTP.** There is no certificate on port 7777, so use the VPN address when you are away from home; on the home network the traffic stays at home.
- **If the token leaks:** make a new one with `python3 -c "import secrets; print(secrets.token_urlsafe(24))"`, put it in the server's `.env` as `DASHBOARD_TOKEN=`, then run `systemctl --user restart ifttt2ntfy-dashboard`. This logs every browser out. Queue API callers need the new token.

## If something is wrong

| Symptom | Cause and fix |
| --- | --- |
| The page does not load | The service is not running, or the address/bind is wrong. Check `systemctl --user status ifttt2ntfy-dashboard` and `journalctl --user -u ifttt2ntfy-dashboard -n 30`. |
| "Could not reach the ntfy server" | The SSH login from the server to the ntfy host is broken. Redo the check in install step 5: `ssh root@ntfy-host docker exec ntfy ntfy user list` must print the user list without asking for a password. |
| Status 403 on a button | The session expired, or the page was open too long. Log in again and press the button again. |
| Deactivate worked but alerts continue | You are subscribed to a different topic. Check the topic name on the Searches page against the topic your phone is subscribed to. |
