# ntfy in plain words

This guide explains ntfy — the part of the chain that carries alerts to your phone — for readers who have never used it. Everything here happens on a server you run yourself; nothing is hosted for you.

## The idea

ntfy is a message relay you run yourself: something sends a short message to a named topic on your server; every device subscribed to that topic shows it as a notification. In this kit, IFTTT is the "something": when Reddit has a post that matches your search, IFTTT sends the listing to your ntfy server, and your phone shows it as a notification within seconds.

## Five words to know

| Word | What it means |
| --- | --- |
| **server** | your ntfy program, reached at your ntfy server address (the address you type or bookmark to reach the server) |
| **topic** | a named channel that messages are filed under; this kit uses names starting `ift-`, for example `ift-gpu-3060` |
| **publish** | send a message: one HTTP POST to `<server>/<topic>` with the message as the body; any service that can make a web request can publish |
| **subscribe** | listen to a topic in the app or browser, so whatever arrives shows up as a notification |
| **message** | title, text, priority, tags, a link, buttons |

## Try it once

Publishing is a plain HTTP request, so you can test it two ways. Both use the `ifttt` user's token, which `python3 -m ntfy_pathway provision ifttt --prefix ift` saves in `secrets/ifttt.env` (the kit's `send` command reads it from there). Run the commands in the project folder. A notification appears only on a phone or browser already subscribed to `ift-gpu-3060` ([Guide 03](03-phone.md), [Guide 04](04-web.md)); until then, the terminal output shows that the server accepted the message.

1. With the kit's own command:

   ```
   python3 -m ntfy_pathway send ift-gpu-3060 "It works" --title "Hello"
   ```

   What you should see: the terminal prints `sent <id>`, and a subscribed phone shows a notification titled "Hello".

2. Or directly with `curl` (the same request the kit sends). First run `. secrets/ifttt.env` (a dot, a space, then the file name), which loads the token into the shell variable `NTFY_TOKEN`:

   ```
   curl -H "Authorization: Bearer $NTFY_TOKEN" -d "It works" "https://ntfy.example.com/ift-gpu-3060?title=Hello"
   ```

   What you should see: the terminal prints the server's reply, one line of JSON starting `{"id":`, and a subscribed phone shows a second notification titled "Hello".

## Who may do what

The server is set to refuse everyone by default: nobody may read or publish anything until you say so. You say so by creating users and writing access rules.

```mermaid
flowchart TB
    A[admin user<br/>manages users and rules]
    I[user ifttt<br/>token, write-only]
    T[(topics ift-gpu-3060, ift-admin, ...)]
    P[user phone<br/>password, read-only]
    S[anyone else]
    A -. creates .-> I
    A -. creates .-> P
    I -- "may publish to ift-*" --> T
    T -- "may be read as ift-*" --> P
    S -- "refused" --x T
```

This kit's users:

| User | How it logs in | What it may do |
| --- | --- | --- |
| `ifttt` | a token kept in `secrets/ifttt.env` (git-ignored, never typed by a person) | may only publish to topics starting `ift-` |
| `phone` | a password you store in a password manager | may only read topics starting `ift-` |
| the admin user | your password | manages the other users and rules; never used by this kit |

A **token** is a long random string starting `tk_` that stands in for a password: a machine can use it without anyone typing it, it can be revoked on its own (leaving every other token working), and it must never be shared or committed to git. The kit stores the `ifttt` user's token in `secrets/ifttt.env` and reads it from there.

An **access rule** is user + topic pattern + permission, where the permission is one of `read-only`, `write-only`, `read-write` or `deny`. A rule for one exact topic beats a rule for a pattern such as `ift-*`. That is how the dashboard's Deactivate works: it adds a `deny` rule for one exact topic (so alerts for that one search stop at once, even though the pattern rule still allows the rest), and later removes it.

## What is in a message

| Part | What it does |
| --- | --- |
| title | the short line shown first in the notification |
| body | the message text |
| priority | 1–5 (1 silent … 3 normal … 5 urgent, can break through Do Not Disturb if you allow it) |
| tags | short words that become emoji, e.g. `rotating_light` → 🚨 |
| click | the link opened when you tap the notification |
| actions | one **Open post** button for Reddit alerts |

## How it reaches the phone

- **Android:** the app keeps its own connection to your server, which is what shows as the permanent "listening" notification; alerts arrive over that connection within seconds.
- **iPhone:** Apple does not allow an app to keep such a connection in the background, so your server asks the public ntfy.sh service to wake the app, which then fetches the message from your server; only a wake-up signal goes through ntfy.sh, not the message text.

What the app's topic screen looks like:

```
ift-gpu-3060                         ntfy.example.com
----------------------------------------------------
🚨 [USA-TX] [H] EVGA RTX 3060 12GB XC [W] PayPal
u/someseller · r/hardwareswap              2 min ago
[ Open post ]
```

The alert has one button, **Open post**, which opens the Reddit thread. Tapping the alert itself opens the same thread. On swap subreddits, comment in the thread first, then message the seller from Reddit.

## Server settings that matter

These are container settings of the ntfy server itself:

| Setting | What it does | Value wanted |
| --- | --- | --- |
| `NTFY_BASE_URL` | the public address of your server; needed for iPhone wake-ups and email | your ntfy server address |
| `NTFY_AUTH_DEFAULT_ACCESS` | what strangers may do with no rule | `deny-all` |
| `NTFY_AUTH_FILE` | where users and rules are stored | a path on a mapped volume so it survives updates |
| `NTFY_BEHIND_PROXY` | tells ntfy a reverse proxy sits in front | `true` when a reverse proxy sits in front |
| `NTFY_UPSTREAM_BASE_URL` | the public service used to wake iPhone apps | `https://ntfy.sh`, for iPhone wake-ups |
| `NTFY_SMTP_SENDER_ADDR`/`_USER`/`_PASS`/`_FROM` | outgoing email settings | see `05-email.md` |

They are changed where the container is defined (the Docker host's web admin page or a compose file), not in this repo. The dashboard's Setup page shows which are set, with values hidden.

## Admin commands, for reference

You can run ntfy's own management commands yourself, over SSH, as `ssh root@ntfy-host docker exec ntfy ntfy <command>`:

| Command | What it shows |
| --- | --- |
| `user list` | every user on the server |
| `access` | all access rules |
| `token list <user>` | the tokens of one user |

You rarely need to: the kit's `provision` command runs these for you (creating the user, writing the access rule, and making or rotating the token).
