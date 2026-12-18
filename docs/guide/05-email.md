# Email alerts, and making ntfy able to send mail

Email alerts are one way to receive notifications when your computer or phone is not reachable — they go straight to your inbox. [Guide 01](01-ntfy-concepts.md) explains what ntfy is.

## How email alerts work

ntfy can send a copy of a message by email when the publisher asks for it (an `Email:` header or `email=` parameter). ntfy does not have its own mailbox: it logs in to a mail provider and sends through it.

```mermaid
flowchart LR
    I[IFTTT or the send command] -- "POST with Email header" --> N[ntfy server]
    N -- "SMTP on port 587 with an app password" --> M[Your mail provider]
    M --> X[Your inbox]
```

## The four settings ntfy needs

ntfy needs four settings to send email, plus `NTFY_BASE_URL` must be set:

| Setting | Meaning | Example |
| --- | --- | --- |
| `NTFY_SMTP_SENDER_ADDR` | mail server **and port**, written `host:port` | `smtp.example.com:587` |
| `NTFY_SMTP_SENDER_USER` | the login | `you@example.com` |
| `NTFY_SMTP_SENDER_PASS` | an app password | (a password from your provider) |
| `NTFY_SMTP_SENDER_FROM` | the From address | `you@example.com` |

**The most common fault is an address without a port.** `smtp.example.com` alone does not work; ntfy accepts the publish request and then fails in the background, so no email ever arrives and nothing looks wrong. Use port 587; port 465 does not work with ntfy.

## Step 1: see what is wrong

If the dashboard is installed ([Guide 06](06-dashboard.md)), open it → **Setup** → **Check ntfy server settings**.

The result looks like this:

```
Setting                 Value            Status
NTFY_SMTP_SENDER_ADDR   sm***om          ok
NTFY_SMTP_SENDER_PASS   set (16 chars)   ok
Email problems found
 - NTFY_SMTP_SENDER_ADDR has no port; it must be host:port, for example ending in :587
```

Without the dashboard, check from the command line. The whole remote command is in double quotes, so the server's shell keeps the `--format` text in one piece:

```
ssh root@ntfy-host "docker inspect ntfy --format '{{range .Config.Env}}{{println .}}{{end}}'" | grep -E '^NTFY_(BASE_URL|SMTP_SENDER_(ADDR|USER|FROM))='
```

This prints the base URL, mail server, login and From address, but not the password. To check that the password is set, run the same command with the last part replaced by `| grep -c '^NTFY_SMTP_SENDER_PASS=.'`: `1` means set, `0` means missing. The output is private; do not paste it anywhere.

## Step 2: get an app password from your mail provider

An app password is a separate password for one program; it can be revoked without changing your real one, and providers with two-step login require it.

General steps: sign in to the provider's website → security or privacy settings → app passwords → create one for "SMTP" or "mail" → copy it once.

Examples:

| Provider | Mail server and port | Where the app password is made |
| --- | --- | --- |
| Fastmail | `smtp.fastmail.com:587` | Settings → Privacy & Security → app passwords |
| Gmail | `smtp.gmail.com:587` | Google Account → Security → 2-Step Verification → App passwords |

Menu names change; search the provider's help for "app password". The From address must be one that account may send as: its own address, or an alias or domain address the provider has verified for it. Otherwise the provider rejects the mail.

## Step 3: change the settings on the ntfy container

### Unraid

1. Open the Unraid web page.
2. Click the **Docker** tab.
3. Click the ntfy container's icon → **Edit**.
4. Find the variable `NTFY_SMTP_SENDER_ADDR` (click "Show more settings" if it is hidden) and set it to `host:587`.
5. Set the user, password and from variables the same way (use **Add another Path, Port, Variable…** → Config Type "Variable" for one that is missing).
6. Check that `NTFY_AUTH_FILE` points into a mapped path (a folder listed among the container's paths), so users and access rules survive.
7. Click **Apply**. Unraid recreates the container; users and rules survive because the auth file is on a mapped path.

### Docker Compose

Edit the `environment:` block of the ntfy service, then run:

```
docker compose up -d
```

## Step 4: test

Both ways publish to topic `ift-admin` with the `ifttt` sender token, so they need [the two logins](../../README.md#create-the-two-logins) made first.

- **Dashboard:** **Setup** → **Send test email**. It sends to the `ALERT_EMAIL` address in the server's `.env`, so set that first (see [Turning email on for a search](#turning-email-on-for-a-search)) and restart the dashboard with `systemctl --user restart ifttt2ntfy-dashboard`.
- **Command line**, in the project folder, with your own address in place of the example:

  ```
  python3 -m ntfy_pathway send ift-admin "email test" --email you@example.com
  ```

  What you should see: `sent <id>`. That only means ntfy accepted the request; it sends the mail in the background.

Check the inbox and the spam folder within a minute.

## If it still does not arrive

Read the server's log:

```
ssh root@ntfy-host docker logs ntfy --tail 50
```

| What the log or reply says | Meaning | Fix |
| --- | --- | --- |
| `missing port in address` | no port | add `:587` |
| `535` or "authentication failed" | wrong login or not an app password | make a new app password |
| `550`/`553` or "sender not allowed" | the From address is not one the account may send as | use the account's own address |
| reply `e-mail notifications are not enabled` | the sender settings are not set at all | step 3 |
| nothing in the log | the publisher did not ask for email | check `ALERT_EMAIL` and the pathway's `email = true` |

## Turning email on for a search

Set `ALERT_EMAIL` in `.env`; set `email = true` in the pathway file; run `render` again; the applet's Additional Headers gain an `Email:` line (queue a request in the dashboard's prompt box, or edit the applet by hand).

## Limits

ntfy allows a burst of 16 emails per sender, then one more per hour. Email can replace the phone app entirely for a low-volume search; a busy search will hit the limit.
