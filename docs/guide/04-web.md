# Get alerts in a browser

This guide gets deal alerts into your browser, for readers who have never used ntfy. The browser is the same place as the phone app: it reads the same topics on the same server — you just read them at a tab instead of from a pocket. [Guide 01](01-ntfy-concepts.md) explains what ntfy is. You need your ntfy server address — the address you reach the server at, for example `https://ntfy.example.com`.

## Subscribe

1. Open your ntfy server address in a browser.

   What you should see: the ntfy page for your server, with no topics listed yet.

2. Click **Subscribe to topic**, type:

   ```
   ift-gpu-3060
   ```

   and click **Subscribe**.

   What you should see: a **Login required** box, because your server refuses anyone who is not logged in. ntfy never lists topics by itself; you subscribe to each one by its name.

3. Enter user `phone` and the password from [Guide 03](03-phone.md), section "Before you start: get a login", then click **Login**. This is the same user the phone app logs in with, so nothing new is created here.

   What you should see: the topic appears in the list on the left, and whatever is published to it shows up on the right.

4. Allow browser notifications when the browser asks, and keep the page (or the installed app, next section) open.

   What you should see: new alerts pop up as desktop notifications while the page is open.

Once subscribed, the page looks like this:

```
ntfy                                   phone ▾
-----------------------------------------------
Subscribed topics      | ift-gpu-3060
 ift-gpu-3060          | 🚨 [USA-TX] [H] EVGA RTX 3060 12GB ...
 + Subscribe to topic  |    u/someseller · r/hardwareswap
```

## Install it as an app (optional)

The ntfy page can run as its own window instead of a tab, which keeps it out of your tab strip and gives it its own notifications. In Chrome or Edge:

1. Open your ntfy server address in that browser, logged in as `phone`.

2. Click the install icon at the right-hand end of the address bar.

   What you should see: a small window opens that is the ntfy page on its own, without the browser's tabs and address bar.

3. Find it in your computer's start menu or launcher, and switch on the setting that starts it when the computer starts.

   What you should see: the window comes back by itself after a restart, so alerts arrive without you opening anything.

## Limits

- The browser or the installed app only notifies **while it is running**. Close it, or shut the computer, and alerts published in the meantime are not shown to you; ntfy keeps them on the server for a while (12 hours by default), and they appear when you open the page again within that time.
- For alerts when the computer is off, use the phone app ([Guide 03](03-phone.md)) or email ([Guide 05](05-email.md)).
- The page shows only what the `phone` user may read: the topics starting `ift-`. Anything else on the server is invisible to this login.

## Test it

1. Send a test message from the project folder:

   ```
   python3 -m ntfy_pathway send ift-gpu-3060 "pipeline test" --title "ifttt2ntfy test" --priority 5
   ```

   What you should see in the terminal:

   ```
   sent <id>
   ```

2. Watch the browser page. Within seconds the alert appears at the top of the topic:

   ```
   ifttt2ntfy test
   pipeline test
   ```

   If desktop notifications are allowed, a notification with the same two lines also pops up.

If the page shows it, the chain from your server to this browser works. This test does not go through IFTTT; real alerts also need the IFTTT applet (see [Guide 02](02-ifttt.md), section "Seeing what happened").
