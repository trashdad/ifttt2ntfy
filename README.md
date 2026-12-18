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

## 5. Setup, step by step

### Before you start

You need Python 3.11 or newer, Git, passwordless SSH access to a running ntfy host with Docker access, an IFTTT Pro account and the ntfy phone app. The examples assume a container called `ntfy`. Replace the example addresses with your own in private settings only.

1. Run `python3 --version`. Look for Python 3.11 or later.
2. Run `git --version`. Git should print its version number.
3. Open your ntfy server address in a browser. You should see the ntfy web app. Check the [ntfy server settings](docs/guide/01-ntfy-concepts.md#server-settings-that-matter) for default access and persistent user storage.
4. Run `ssh root@ntfy-host docker exec ntfy ntfy user list` with your SSH target and container name. You should see the user list without a password prompt.
5. Sign in to your IFTTT Pro account and open **My Applets**. You should see your applets page, which may be empty.
6. Install **ntfy** from Google Play, F-Droid or the App Store. Look for the ntfy icon on your phone.

### Prepare the project

1. Run `git clone <repo address>`, replacing the entire placeholder with the clone address from the repository's **Code** menu. Git creates the `ifttt2ntfy` folder.
2. Run `cd ifttt2ntfy`. You should get a fresh prompt in the project folder. Run the remaining kit commands here.
3. Run `cp .env.example .env`. This creates your private settings file without printing anything.
4. Open `.env` with `nano .env`. You should see the sample settings.
5. Replace the sample values in these four lines. You should see your server's public HTTPS address, SSH destination, Docker container name and a comma-separated list of private words to block from commits. Leave the last value blank if you have no extra words.

   ```dotenv
   NTFY_BASE_URL=https://ntfy.example.com
   NTFY_SSH_TARGET=root@ntfy-host
   NTFY_CONTAINER=ntfy
   SECRET_SCAN_EXTRA=
   ```

6. Press **Ctrl+O**, **Enter**, then **Ctrl+X** to save and close the file. You should be back at the prompt.
7. Run `git config core.hooksPath .githooks`. A quiet return to the prompt means Git has saved the hook location for this clone. The secret guard now checks staged files before each commit.

### Create the two logins

Both commands use the [SSH and container settings in `.env`](#prepare-the-project). The prefix `ift` covers topics whose names start with `ift-`.

1. Run `python3 -m ntfy_pathway provision ifttt --prefix ift`. The sender gets a token. With the default secrets folder you should see this line.

   ```text
   user ifttt: write-only on ift-*; token saved to secrets/ifttt.env
   ```

2. Run `python3 -m ntfy_pathway provision phone --prefix ift --read`. For a new reader, the output says `read-only on ift-*` and shows the password once. An existing reader keeps its password.
3. Save the new password in your password manager under `phone`. Check that you can find the entry before closing the terminal. For a lost password, see [Day to day](#6-day-to-day).

### Choose where alerts arrive

Use [your server address](#prepare-the-project) and the [phone login](#create-the-two-logins) on both phone and browser. Subscribe to each topic by name. Signing in alone leaves the topic list empty on a new device.

1. In ntfy, open **Settings** → **Manage users** → **Add user** on Android or **Settings** on iPhone. Add your server address, `phone` and its saved password as shown in the [phone guide](docs/guide/03-phone.md). You should see the saved account.
2. Tap **+** and enter `ift-gpu-3060`. The topic field should show that exact name.
3. Select **Use another server** and enter your ntfy server address. Check that the address shown is yours.
4. Tap **Subscribe**. You should see `ift-gpu-3060` in the app. Allow notifications if prompted.
5. For browser alerts, open your server address and choose **Subscribe to topic** → `ift-gpu-3060` → **Subscribe**. On a fresh browser you should see **Login required**.
6. Enter the same phone login and click **Login**. The topic should appear in the sidebar. Keep the page open and allow notifications as described in the [web guide](docs/guide/04-web.md#subscribe).
7. For optional email, configure the container's [four mail settings](docs/guide/05-email.md#the-four-settings-ntfy-needs). Check that the container has an outgoing mail server and port, login, app password and sender address.
8. With the [sender token](#create-the-two-logins) in place, run `python3 -m ntfy_pathway send ift-admin "email test" --email you@example.com` using your own recipient address. Look for `sent <id>` and check the inbox and spam folder for the test.
9. For email alerts, set `ALERT_EMAIL` in [`.env`](#prepare-the-project) to the address that received the test. The line should look like `ALERT_EMAIL=you@example.com`.
10. Set `email = true` in `pathways/gpu-3060.toml` as described in the [email guide](docs/guide/05-email.md#turning-email-on-for-a-search). The render step below should then include an `Email:` header.

### Test delivery

These checks use the [sender token](#create-the-two-logins) and [subscriptions](#choose-where-alerts-arrive). Both go directly to ntfy and bypass IFTTT.

1. Run `python3 -m ntfy_pathway send ift-gpu-3060 "pipeline test" --title "ifttt2ntfy test"`. Look for `sent <id>` in the terminal and a notification titled **ifttt2ntfy test** with the text **pipeline test**.
2. Run `python3 -m ntfy_pathway selftest pathways/gpu-3060.toml`. Look for `OK: ntfy accepted the hostile title (message <id>)`. Expand the notification to check that the punctuation and emoji survived intact.

   ```text
   SELFTEST [USA-NY] [H] RTX 3060 12GB "Like New" & 27" monitor #1 + 50% off 🖥️ [W] PayPal
   ```

### Connect Reddit to ntfy

1. Open the first search's Reddit preview in [Writing a search](docs/guide/02-ifttt.md#writing-a-search). You should see the past week's results from the two swap communities, newest first.
2. Count the matching posts, including wanted ads. Multiply the count by 150.5 for a monthly credit estimate. For example, 10 matches a week means about 1,505 credits a month.
3. Run `python3 -m ntfy_pathway render pathways/gpu-3060.toml` with the [sender token](#create-the-two-logins) in place. You should see the Reddit trigger and Webhooks action as JSON. **Keep the output private. It contains the token.**
4. In a private session with Claude connected to your IFTTT account, give Claude the rendered fields and ask, “Create and enable one IFTTT applet using these trigger and action fields exactly.” Only Claude with the IFTTT connector or you [entering the fields by hand on IFTTT](docs/guide/02-ifttt.md#the-trigger-field-by-field) can create the applet. Look for **Reddit gpu-3060 → ntfy ift-gpu-3060** under **My Applets**.
5. Open that applet. Its switch should read **Connected**. If it says **Connect**, click it to enable the applet.

### Install the dashboard and open your first alert

1. Follow [Install it on the Linux server](docs/guide/06-dashboard.md#install-it-on-the-linux-server) using the private [settings](#prepare-the-project) and [sender token](#create-the-two-logins). The service log should include `dashboard listening on` followed by the configured address.
2. On the server, run `systemctl --user status ifttt2ntfy-dashboard`. Look for `active (running)`.
3. Open the dashboard address from the installation guide and enter the dashboard token created there. Click **Log in** to see **Searches**.
4. When a new post matches, look for the [listing title, author and subreddit](#3-what-an-alert-looks-like) on your phone. Tap **Open post** to read the listing on Reddit. On r/hardwareswap, comment publicly before using **Message seller**.

## 6. Day to day

Use the [dashboard login](#install-the-dashboard-and-open-your-first-alert) for page actions. Run commands from the [configured project folder](#prepare-the-project) with the [provisioned credentials](#create-the-two-logins).

| I want to… | Do this |
| --- | --- |
| Add a search | Choose **Add search** → **Continue**, count the preview results, enter the count and review the estimate. **Create search** queues the applet. Subscribe to the new topic by name. |
| Pause or resume a search | Under **Searches**, choose **Deactivate** or **Reactivate** and confirm. Deactivation blocks delivery immediately. Matching posts still cost credits until the applet is off. Reactivation removes the block and cancels a pending switch-off or queues a switch-on. |
| Ask for any other change | Open **Queue**, type in the prompt box and press **Queue this request**. Tell Claude “process the dashboard queue”. |
| Test without spending credits | Press **Send test alert (free)** or repeat the [`send` command](#test-delivery). Look for a notification on the subscribed device. |
| Check credits | Review runs in [IFTTT Activity](https://ifttt.com/activity). Compare **Estimated monthly credits** under **Searches** with your budget. The total is an estimate. |
| Rotate the IFTTT token | Run `python3 -m ntfy_pathway provision ifttt --prefix ift --rotate` where the current token is stored. Repeat [render](#connect-reddit-to-ntfy) for each affected pathway and replace **Additional Headers** in each applet with the new headers. Update any private copies of the token on the dashboard server. |
| Get a new phone password | Run `python3 -m ntfy_pathway provision phone --prefix ift --read --rotate`. Save the one-time password and update the [phone and browser logins](#choose-where-alerts-arrive). |
| Let a script send alerts | Review [AGENTS.md](AGENTS.md) for repository rules. Give the script its own write-only user and follow the [publishing example](docs/guide/01-ntfy-concepts.md#try-it-once) with that user's token. |

## 7. Costs and limits

IFTTT Pro checks Reddit about every five minutes. Only matches cost credits. Each matching post uses **35 credits** against the **20,000 credits per month** shared by all your applets. The dashboard's default budget of 8,000 leaves room in your estimate for other automations. All tests in this kit are free of IFTTT charges.

ntfy allows a burst of **16 emails per sender**, then replenishes the allowance by one email per hour. For a busy search, use phone or browser alerts so the email limit does not leave gaps.

## 8. Troubleshooting

| Symptom | What to check |
| --- | --- |
| No alerts at all | Repeat [the delivery test](#test-delivery). If the phone stays silent, verify the server and topic in [ntfy](docs/guide/03-phone.md#if-nothing-arrives). On Android choose **Settings** → **Apps** → **ntfy** → **Battery** → **Unrestricted**. If the test arrives, check **Searches** for a deactivated search, **My Applets** for **Connected** and [IFTTT Activity](https://ifttt.com/activity) for failed runs or no matches. |
| `send` reports a missing token, `401` or `403` | Check that [provision](#create-the-two-logins) saved the current token to `secrets/ifttt.env`. The topic must start with `ift-`. A deactivated search blocks even a valid sender. Use **Reactivate** to restore access. |
| Titles are garbled or cut off | Set `title_in = "header"` in the pathway file. [Render again](#connect-reddit-to-ntfy) and update the applet's URL and **Additional Headers** together. |
| No email | Check `ALERT_EMAIL`, `email = true` and the applet's `Email:` header. Follow the [mail test and log checks](docs/guide/05-email.md#step-4-test). |
| Dashboard unreachable | Check your VPN or home network, the configured bind address and [service status and logs](docs/guide/06-dashboard.md#if-something-is-wrong). |
| Secret scan blocks a commit | Remove the named value from the file and its staged copy. Move private settings to `.env`. Run `python3 -m ntfy_pathway.secret_scan --all` to check again. Keep the hook enabled. |

## 9. Security (public repo)

Never commit real server names, domains, addresses, account details, passwords, tokens, rendered applets or private searches. Keep these Git-ignored locations private, including their backups.

| Location | Contents |
| --- | --- |
| `.env` | Server and dashboard settings, email address and extra words for the secret scan |
| `secrets/` | Sender tokens |
| `state/` | Applet IDs, private searches in `state/pathways/` and the dashboard queue |
| `out/` | Rendered applets containing authorization headers |
| `local/` | Private notes |

The [pre-commit hook](#prepare-the-project) scans staged files for secrets and words listed in `SECRET_SCAN_EXTRA`. A finding blocks the commit. Review changes yourself too, especially before sharing terminal output.

The [three ntfy users](#2-how-ntfy-works-in-plain-words) have different permissions. The administrator manages users, tokens and access rules. Keep that login out of applets. The `ifttt` token can only write to `ift-*`. The `phone` password only permits reading those topics. A denial for one exact topic overrides the broader write permission.

Bind the [dashboard](docs/guide/06-dashboard.md#safety) to one private home or VPN address. Never forward its port to the internet. It uses plain HTTP, so use the VPN away from home. A separate token protects login and the queue API. Confirmation pages let you review changes, and form tokens protect against cross-site request forgery (CSRF), where another site tries to submit a form through your browser. Setup masks sensitive values. The prompt box only saves text in the queue. It never runs commands.

## 10. Glossary

| Term | Meaning |
| --- | --- |
| Topic | A named channel on one ntfy server, such as `ift-gpu-3060`. |
| Publish | Send a message to a topic. |
| Subscribe | Follow a topic by name on a specific server to receive its messages. |
| Token | A secret a program presents to prove it has permission to act. |
| Access rule | A permission that allows or denies a user access to one topic or a group of topics. |
| Applet | An IFTTT automation that connects a trigger to an action. |
| Trigger | The event that starts the applet, here a new Reddit post matching the search. |
| Action | What happens next, here a web request that publishes the alert. |
| Ingredient | A field from the triggering post, such as `{{Title}}`, that IFTTT fills in for each run. |
| Credit | A unit IFTTT deducts from the monthly allowance when an applet runs. |
| Pathway | One search and its topic, described by a file in `pathways/` or privately in `state/pathways/`. |
| Queue | The dashboard's list of jobs awaiting attention. |
| Job | One requested change, such as switching off an applet. |
| Orchestrator | The person or agent that reads the queue, carries out jobs and records the results. |
