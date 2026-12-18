# ifttt2ntfy

ifttt2ntfy watches Reddit for posts that match a keyword search and forwards every match to your phone through IFTTT and your own ntfy server. You get a push notification within about five minutes, long before the post scrolls away.

**Guides**

- [1. ntfy concepts](docs/guide/01-ntfy-concepts.md)
- [2. IFTTT](docs/guide/02-ifttt.md)
- [3. Phone](docs/guide/03-phone.md)
- [4. Web](docs/guide/04-web.md)
- [5. Email](docs/guide/05-email.md)
- [6. Dashboard](docs/guide/06-dashboard.md)

## 1. What this is

This is for anyone hunting a bargain on a used-parts forum without staring at Reddit all day: when a seller posts a listing that matches a keyword search, IFTTT notices it and sends it through your own ntfy server to your phone, usually within about five minutes. The first use that inspired the setup was watching for RTX 3060 12GB listings on r/hardwareswap, but the same chain works for any search you care about.

```mermaid
flowchart LR
    R[New Reddit post] --> T{{IFTTT Reddit trigger<br/>keyword search, about every 5 min}}
    T -- "match, 35 credits" --> W[IFTTT Webhooks<br/>Make a web request]
    T -. "no match, 0 credits" .-> X((nothing happens))
    W -- "HTTPS POST with token" --> N[(ntfy server<br/>topic ift-gpu-3060)]
    N --> P[Phone app]
    N --> B[Web app]
    N -.-> E[Email, optional]
```

- **New Reddit post**: a new post in one of the subreddits your search watches (for example r/hardwareswap); only the ones that match your search matter.
- **IFTTT Reddit trigger**: the watch that runs your keyword search (for example "RTX 3060 12GB") about every 5 minutes and decides whether a post matches.
- **Nothing happens**: posts that do not match the search are ignored and cost nothing.
- **IFTTT Webhooks**: the IFTTT action that sends the matching post onward by making an HTTP request.
- **ntfy server**: a small program you run yourself that receives the request and publishes it to a named channel, the topic `ift-gpu-3060`.
- **Phone app**: the ntfy app on your phone, which shows the alert as a notification.
- **Web app**: the same ntfy server's built-in web page, so you can also read alerts in a browser.
- **Email, optional**: an extra delivery route, so a matching post can also arrive by email at `you@example.com`.

## 2. How ntfy works, in plain words

- **The server** is a small program you run on your own machine (for example a cheap VPS at `root@ntfy-host`); its only job is to receive messages and pass them along.
- **Topics** are named channels that messages are filed under, for example `ift-gpu-3060` for GPU hunt alerts; everything that arrives on a topic goes to everyone allowed to read it.
- **Publishing** means sending one HTTP POST to `<server>/<topic>` with the message as the body; that is all IFTTT does, so any service that can make a web request can publish.
- **Subscribing** means the ntfy app keeps a connection open to your server and shows you whatever arrives on the topics you follow, within seconds.
- **Users, tokens and access rules**: the server refuses everyone by default, so you create a user for each sender (each with a secret token) and one for each reader, and write access rules saying which user may post to or read which topics.
- **Priority 1–5** controls how urgent a message looks (1 lowest, 5 urgent), **tags** are emoji shown next to the alert (🚨 for a deal), and **action buttons** turn part of an alert into a tap target, for example "Open post".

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

| User | How it logs in | What it may do |
| --- | --- | --- |
| `admin` | password | create users and tokens, write the access rules |
| `ifttt` | secret token, never typed by a person | publish only to topics named `ift-*` |
| `phone` | password | read only the topics named `ift-*` |

## 3. What an alert looks like

```
🚨 [USA-TX] [H] EVGA RTX 3060 12GB XC [W] PayPal, Local Cash
u/someseller · r/hardwareswap
[ Open post ]  [ Message seller ]
```

- **Tap the alert** (or its **Open post** button): opens the Reddit post in your browser so you can read the full listing.
- **Message seller**: starts a Reddit message to the post's author, `u/someseller`, so you can ask whether it is still available.
- Note that r/hardwareswap asks you to comment publicly on the post before messaging the seller; the button saves you the trip, but the comment is still required there.

## 4. One alert's journey

```mermaid
sequenceDiagram
    participant R as Reddit
    participant I as IFTTT
    participant N as ntfy server
    participant P as Your phone
    Note over R: A seller posts an RTX 3060 listing
    loop about every 5 minutes
        I->>R: Any new posts matching the search?
    end
    R-->>I: Yes, one new post
    Note over I: The applet runs and costs 35 credits
    I->>N: POST to topic ift-gpu-3060 with title, link and token
    N-->>I: 200 OK
    N->>P: Notification within seconds
    P->>R: You tap Open post
```

- **Timings**: IFTTT checks for new matching posts about every 5 minutes on a Pro plan; once IFTTT sends the request, ntfy delivers the notification within seconds, so most alerts arrive within about five minutes of the post. IFTTT does not promise this: at busy times its checks can run later.
- **Cost**: each matching post uses 35 IFTTT credits from your monthly allowance; posts that do not match cost nothing, because the trigger stops before the action runs.
