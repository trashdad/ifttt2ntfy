# Get alerts on your phone

This guide gets deal alerts onto your phone, on Android or iPhone, for readers who have never used ntfy. The ntfy app is what shows the alerts; [Guide 01](01-ntfy-concepts.md) explains what ntfy is. You need your ntfy server address — the address you reach the server at, for example `https://ntfy.example.com`.

## What must be in place first

This guide assumes three things are ready. If one is missing, do it first:

1. **Python 3.11 or newer.** Check with `python3 --version`.
2. **The settings file.** In the project folder, copy `.env.example` to `.env` and fill in each value. The commands below read it.
3. **SSH from this computer to the ntfy server.** `provision` runs ntfy's admin commands on the server over SSH, using `NTFY_SSH_TARGET` from `.env`. Check with `ssh <your NTFY_SSH_TARGET> true`: it must finish without asking for a password.

## Before you start: get a login

Your server is set to refuse everyone who is not logged in, so the phone needs its own login. Create the `phone` user once, in the project folder:

1. Run:

   ```
   python3 -m ntfy_pathway provision phone --prefix ift --read
   ```

   What you should see: one line printed, shaped like

   ```
   user phone: read-only on ift-*; password (shown once): …
   ```

   The `…` is the password itself. It is shown only this one time.

2. Copy that password into your password manager now, before you close the terminal. The command never shows it again.

This login is read-only over every topic starting `ift-`, which is exactly what a phone needs: it may read the alerts but nothing else. If you ever lose the password or want a fresh one, run the same command with `--rotate` added (`python3 -m ntfy_pathway provision phone --prefix ift --read --rotate`); it prints a new password the same way.

## Android

1. Install the **ntfy** app from Google Play or F-Droid.

2. Add the login: open the app's menu → **Settings** → **Manage users** → **Add user**. Fill in:
   - your ntfy server address,
   - user: `phone`,
   - the password from the previous section.

   What you should see: the user appears in the list.

3. Back on the app's main screen, tap **+**.

4. In the topic name field, type:

   ```
   ift-gpu-3060
   ```

5. Tick **Use another server** and enter your ntfy server address. Without this tick the app subscribes on the public default server, where your alerts never arrive (see "If nothing arrives" below).

6. Tap **Subscribe**.

   What you should see: the topic appears in the app's list.

7. Expect a permanent **"listening" notification** in the notification shade. It is there because the Android app keeps its own connection to your server, which is how alerts reach it within seconds. If it bothers you, long-press it and hide that one notification category — alerts keep arriving; only that status notice is hidden.

8. Set the battery permission: open Android **Settings** → **Apps** → **ntfy** → **Battery** → **Unrestricted**. If this is left on a power-saving mode, Android may hold the connection and alerts arrive late.

9. If you want deal alerts to break through **Do Not Disturb**: in the Android notification settings for ntfy, allow the max-priority ntfy notification category to override Do Not Disturb.

10. Choose the alert sound: open the topic's settings in the app and pick the sound you want for its notifications.

## iPhone

1. Install the **ntfy** app from the App Store.

2. Add the login: in the app, open **Settings** and add a user — your ntfy server address, user `phone`, and the password from the previous section.

3. Tap **+**.

4. In the topic name field, type:

   ```
   ift-gpu-3060
   ```

5. Switch on **Use another server** and enter your ntfy server address.

6. Tap **Subscribe**, and when iOS asks, **allow notifications** for the app.

   What you should see: the topic appears in the app's list, and alerts arrive.

Alerts are instant on iPhone because the server wakes the app through the public ntfy.sh service, which then fetches the message from your server. If alerts only appear when you open the app, the wake-up is not happening: the server's `NTFY_UPSTREAM_BASE_URL` or `NTFY_BASE_URL` setting is missing (see the "Server settings that matter" table in [Guide 01](01-ntfy-concepts.md)).

Reddit alerts have one button, **Open post**, which opens the thread. If the button is hidden on iPhone, tap the alert itself to open the thread. On swap subreddits, comment in the thread first, then message the seller from Reddit.

## Test it

1. Send a test message from the project folder:

   ```
   python3 -m ntfy_pathway send ift-gpu-3060 "pipeline test" --title "ifttt2ntfy test" --priority 5
   ```

   What you should see in the terminal:

   ```
   sent <id>
   ```

2. Watch the phone. Within seconds it shows a notification like this:

   ```
   ifttt2ntfy test
   pipeline test
   ```

If the phone shows it, the chain from server to phone works; everything after this point is the IFTTT applet doing the sending.

## A new search later

Each search has its own topic, named `ift-<name>`. The login you made above already covers every `ift-` topic, so a new search needs no new login and no new command here — repeat only the "tap **+**, enter the topic, Subscribe" steps from the Android or iPhone section above, with the new topic's name.

## If nothing arrives

| Symptom | Fix |
| --- | --- |
| No alert ever arrives | The topic was subscribed on the app's default server instead of yours: delete the topic in the app and add it again with **Use another server** ticked and your ntfy server address entered. |
| Alerts arrive late on Android | The app's battery setting is not **Unrestricted**: Android **Settings** → **Apps** → **ntfy** → **Battery** → **Unrestricted** (see the Android section). |
| The app says "forbidden", or the topic shows up empty | The `phone` user is not added in the app, or the password is wrong: re-check the user and password in the app's user settings, and rotate the password if needed. |
| On iPhone, alerts only appear while the app is open | The server's wake-up setting is missing: `NTFY_UPSTREAM_BASE_URL` or `NTFY_BASE_URL` (see [Guide 01](01-ntfy-concepts.md)). |
| The test works, but no real alerts come | The IFTTT applet is switched off, or no matching posts have appeared yet: check it in [Guide 02](02-ifttt.md), section "Seeing what happened". |
