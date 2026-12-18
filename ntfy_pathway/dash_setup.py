"""Dashboard routes for the setup page: quick links, env table, server check, test email."""
from __future__ import annotations

from ntfy_pathway.config import read_token
from ntfy_pathway.dash_app import App, Request, Response, route
from ntfy_pathway.dash_html import esc, page, post_button, table
from ntfy_pathway.envdoc import env_rows
from ntfy_pathway.publish import send
from ntfy_pathway.serverdoc import fetch_container_env, server_rows, smtp_findings


@route("GET", "/setup")
def _setup_page(app: App, req: Request, sess) -> Response:
    """GET /setup: quick links, env table, server check button, test email button."""
    csrf = sess.csrf

    # Section 1: Quick links
    admin_url = app.env.get("NTFY_HOST_ADMIN_URL") or ""
    links = [
        f'<a href="{esc(app.settings.base_url)}">Open the ntfy web app</a>',
        '<a href="https://ifttt.com/my_applets">IFTTT: my applets</a>',
        '<a href="https://ifttt.com/activity">IFTTT: activity</a>',
    ]
    if admin_url:
        links.append(f'<a href="{esc(admin_url)}">Admin page of the ntfy host</a>')
    links.append('<a href="/help">Help and diagrams</a>')
    quick_links = "".join(links)

    # Section 2: This kit's settings (.env)
    env_table = table(
        ["Setting", "Value", "Status", "What it is"],
        [[esc(row["name"]), esc(row["shown"]), esc(row["status"]), esc(row["what"])]
         for row in env_rows(app.env)]
    )
    env_section = "".join([
        "<h2>This kit's settings (.env)</h2>",
        "<p>Change these in the file <code>.env</code> in the kit's folder on this server, "
        "then restart the dashboard. Values are hidden on purpose.</p>",
        env_table,
    ])

    # Section 3: ntfy server settings
    server_section = "".join([
        "<h2>ntfy server settings</h2>",
        post_button("/setup/check-server", "Check ntfy server settings", csrf),
        "<p>These are set where the ntfy container is defined, not in this kit. "
        "See the email guide (<a href=\"/guides/05-email.md\">docs/guide/05-email.md</a>) for how to change one.</p>",
    ])

    # Section 4: Email
    email_section = "".join([
        "<h2>Email</h2>",
        post_button("/email/test", "Send test email", csrf),
        "<p>Test email goes to the ALERT_EMAIL address through ntfy.</p>",
    ])

    body = "".join([
        "<h1>Setup</h1>",
        "<h2>Quick links</h2>",
        f'<div class="quick-links">{quick_links}</div>',
        env_section,
        server_section,
        email_section,
    ])
    return Response(body=page("Setup", body, csrf=csrf))


@route("POST", "/setup/check-server")
def _check_server(app: App, req: Request, sess) -> Response:
    """POST /setup/check-server: fetch container env, show server settings and SMTP findings."""
    csrf = sess.csrf

    # Fetch container environment via docker inspect
    container_env = fetch_container_env(app.settings, runner=app.runner)

    # Build server settings table
    settings_table = table(
        ["Setting", "Value", "Status", "What it does", "Wanted"],
        [[esc(row["name"]), esc(row["shown"]), esc(row["status"]), esc(row["what"]), esc(row["want"])]
         for row in server_rows(container_env)]
    )

    # SMTP findings
    findings = smtp_findings(container_env)
    if findings:
        findings_html = "<h3>Email problems found</h3><ul>" + "".join(f"<li>{esc(f)}</li>" for f in findings) + "</ul>"
    else:
        findings_html = "<p>Email settings look complete.</p>"

    body = "".join([
        "<h1>ntfy server settings</h1>",
        settings_table,
        findings_html,
        '<a href="/setup">Back to setup</a>',
    ])
    return Response(body=page("Server settings", body, csrf=csrf, nav=False))


@route("POST", "/email/test")
def _test_email(app: App, req: Request, sess) -> Response:
    """POST /email/test: send a test email to the ALERT_EMAIL address."""
    csrf = sess.csrf

    if not app.settings.alert_email:
        raise ValueError("ALERT_EMAIL is not set in .env")

    topic = app.env.get("NTFY_ADMIN_TOPIC") or "ift-admin"
    token = read_token(app.settings, app.settings.ifttt_user)

    send(app.settings, topic, "Test email from the ifttt2ntfy dashboard.",
         token=token, title="ifttt2ntfy test email",
         email=app.settings.alert_email, opener=app.opener)

    body = "".join([
        "<h1>Test email sent</h1>",
        "<p>ntfy accepted the request. Check your inbox and spam folder within a minute. "
        "ntfy sends mail in the background, so a wrong mail setting does not show here: "
        "if nothing arrives, press Check ntfy server settings and read <a href=\"/guides/05-email.md\">docs/guide/05-email.md</a>.</p>",
        '<a href="/setup">Back to setup</a>',
    ])
    return Response(body=page("Test email", body, csrf=csrf, nav=False))
