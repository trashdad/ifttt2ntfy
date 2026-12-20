# IFTTT: the part that watches Reddit

This guide explains IFTTT — the part of the chain that watches Reddit for matching posts and sends them to your ntfy server — for readers who have never used it. [Guide 01](01-ntfy-concepts.md) covers ntfy itself.

## Words to know

| Word | What it means |
| --- | --- |
| **applet** | one automation on your account: "if this, then that"; each applet is a separate thing you can switch on or off |
| **trigger** | the "if": here Reddit's "Any new post in subreddit" trigger with a search, so it fires only for posts that match |
| **action** | the "then": here Webhooks' "Make a web request", which sends an HTTP POST to your ntfy server |
| **ingredient** | a value taken from the trigger and used inside the action, written `{{Title}}`, `{{PostURL}}`, `{{Author}}`, `{{Subreddit}}` — IFTTT fills these in for every run |
| **credit** | what IFTTT charges per run; your plan has a monthly pool (see below) |

## What a run costs

Every time the applet runs it costs **35 credits**: 15 for the Reddit trigger and 20 for the web request. Your plan has **20,000 credits a month**, shared with every other applet on the account (for example an existing Discord applet).

The applet runs **only for posts that match the search**, so the search words are the budget control. Rough monthly cost for one search:

| Matches per week | Credits a month |
| --- | --- |
| 10 | ≈ 1,505 |
| 25 | ≈ 3,762 |
| 53 | ≈ 7,976 |

An applet with **no search words** would run for every new post in the subreddits and could empty the month's credits in days. This kit refuses to make one: a search that renders to an empty query is rejected before any applet is created.

## The trigger, field by field

The first search's trigger (`Reddit` → "Any new post in subreddit"), exactly as configured:

| Field | Value | Notes |
| --- | --- | --- |
| Subreddit | `hardwareswap+homelabsales` | several names are joined with `+`, written without the `r/` prefix; IFTTT silently skips a name that does not exist, so a typo just means that subreddit is not watched |
| Search for | `title:(3060 OR rtx3060) NOT title:ti` | the keyword filter; only matching posts cost credits (see the next two sections) |
| NSFW | `include` | Include all matching posts by default. Set `nsfw = "exclude"` in the pathway to skip NSFW posts. |
| Media type | `any` | left at the default |

## Writing a search

The search uses Reddit's own search syntax:

| Syntax | What it does |
| --- | --- |
| `title:4070` | the word `4070` must appear in the post title |
| `title:(3060 OR rtx3060)` | either word may appear |
| `NOT title:ti` | posts with `ti` in the title are left out (for example to skip "3060 Ti") |
| `title:"like new"` | the exact phrase `like new` must appear |

Always preview a search before using it:

1. Open `https://www.reddit.com/r/<names joined with +>/search/?q=<search>&restrict_sr=1&sort=new&t=week` with your subreddits and search filled in — for the first search: `https://www.reddit.com/r/hardwareswap+homelabsales/search/?q=title:(3060 OR rtx3060) NOT title:ti&restrict_sr=1&sort=new&t=week`.
2. Count the posts from the last week. That count is your budget estimate: multiply by 150.5 and round (see the table above). Add the result to the monthly cost of your other searches and keep the total under this kit's budget, `IFTTT_MONTHLY_BUDGET` in `.env` (8,000 credits a month unless you change it); the rest of the 20,000-credit pool stays free for your other applets.
3. Note how many of them are "wanted" posts (`[W]`) rather than listings you would buy from — those will alert you too.

## The action, field by field

The action (`Webhooks` → "Make a web request"), exactly as configured:

| Field | Value | Notes |
| --- | --- | --- |
| URL | your ntfy server address + the topic, for example `https://ntfy.example.com/ift-gpu-3060?...` | the title, link, priority, tags and buttons all ride along as query parameters on this address |
| Method | `POST` | |
| Content Type | `text/plain` | |
| Additional Headers | `Authorization: Bearer <token>` | plus an `Email: you@example.com` header when the pathway has email turned on |
| Body | `u/{{Author}} · r/{{Subreddit}}` | shown under the notification; ingredients are filled in per run |

In the URL, the title is written `<<<{{Title}}>>>`. The angle brackets tell IFTTT to **escape** the text: a post title containing `&`, `#` or quotes is percent-encoded on the way in, so it can never break the address or inject extra parameters. A bare `{{Title}}` would be pasted in raw and could.

You never type these fields by hand. This command prints every field of an applet, the token included:

```
python3 -m ntfy_pathway render pathways/<name>.toml
```

Treat its output as a secret: never paste it into a public place or commit it.

## Seeing what happened

- `https://ifttt.com/activity` lists each run with success or failure.
- `https://ifttt.com/my_applets` lists the applets on your account.

What the applet's own page looks like:

```
Reddit gpu-3060 → ntfy ift-gpu-3060
[ Connected ●——— ]        Run 14 times · last run 6 minutes ago
If    Any new post in subreddit   (hardwareswap+homelabsales)
Then  Make a web request
```

## Switching an applet off or on by hand

1. Open `https://ifttt.com/my_applets`.
2. Click the applet you want to change.
3. Click the **Connected** switch so it shows **Connect**. While it is off, the applet stops checking Reddit and stops spending credits; existing alerts stay delivered because nothing new is sent.
4. Click the switch again (**Connect** → **Connected**) to turn it back on.

If you did this because of a dashboard job, finish the loop: open the dashboard's Queue page and press **Mark done** on that job.

## Who creates applets

- **Claude with the IFTTT connector** creates and edits applets from the rendered settings; that is what this kit's `render` output is for.
- **By hand** you can do the same on ifttt.com, using the two field tables above.
- Nothing else in this kit can change IFTTT: the dashboard queues a job (which you or Claude then carry out) instead of touching IFTTT itself.
