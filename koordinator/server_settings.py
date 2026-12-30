"""Server settings are bound to an account, never an organization alias."""
from datetime import timezone
from html import escape

from starlette.responses import HTMLResponse, RedirectResponse

from koordinator import backups
from koordinator.dashboard_views import page
from koordinator.i18n import tr
from koordinator.workspace import CoordinationError, require


async def settings(request, directory, username, headers):
    require(directory.server_admin(username))
    error = ""
    if request.method == "POST":
        async with request.form(max_files=0, max_fields=2) as fields:
            action = fields.get("action")
            if action in ("promote", "demote"):
                try:
                    directory.set_server_admin(fields.get("username", "").strip(), action == "promote", actor=username)
                except CoordinationError:
                    error = tr("Check the account login and your permissions.")
            else:
                backups.configure(directory.path, username, action)
        if not error:
            project = request.query_params.get("project")
            if request.path_params.get("key") and project in directory.orgs[request.path_params["key"]].entries:
                return RedirectResponse(f"?project={project}", 303, headers=headers)
            return RedirectResponse("?server=1", 303, headers=headers)
    with directory.path.connection() as db:
        admins = db.execute("SELECT username FROM server_administrator ORDER BY username").fetchall()
        state = db.execute("SELECT * FROM backup_state").fetchone()
    rows = []
    for (account,) in admins:
        button = (f'<button class="button secondary" name="action" value="demote">{tr("Remove admin role")}</button>'
                  if account != username else tr("You"))
        rows.append(f'<form method="post" class="admin-row"><input type="hidden" name="username" '
                    f'value="{escape(account)}"><strong>{escape(account)}</strong>{button}</form>')
    when = state["succeeded"]
    last = when.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if when else tr("No backups yet")
    if state["requested"]:
        status = tr("Queued")
    elif state["failure"]:
        status = tr("Backup failed") + " · " + escape(state["failure"])
    elif state["attempted"] and (not when or state["attempted"] > when):
        status = tr("Running or interrupted")
    else:
        status = ""
    if when:
        last += f' · {state["bytes"]:,} B'
        if not (backups.destination(directory.path) / state["archive"] / "database.dump").is_file():
            status = tr("Backup file missing")
    toggle = "pause" if state["daily"] else "daily"
    return HTMLResponse(page(f"""<main class="container project-config">
        <a href="/">{tr('Organizations')}</a><h1>{tr('Server settings')}</h1>
        <section class="panel office-card"><h2>{tr('Server administrators')}</h2>
        <p class="muted">{tr('Server admins can create organizations, manage server admins and schedule backups.')}</p>
        {''.join(rows)}
        <form class="office-form" method="post">
        <label>{tr('Account login')}<input name="username" required autocomplete="off"></label>
        <button class="button primary" name="action" value="promote">{tr('Make admin')}</button></form>
        <p role="alert">{error}</p></section>
        <section class="panel office-card"><h2>{tr('Backups')}</h2>
        <p>{tr('Daily backups')} · {tr('On') if state["daily"] else tr('Off')}</p>
        <p>{tr('Last successful backup')} · {last}</p>
        <small>{escape(state["archive"] or "")}</small>
        <p role="status">{status}</p>
        <p class="muted">{tr('Includes PostgreSQL and local Drive files. Back up S3 separately. Copies stay on disk until removed by an operator.')}</p>
        <form class="office-form" method="post">
        <button class="button primary" name="action" value="run">{tr('Back up now')}</button>
        <button class="button secondary" name="action" value="{toggle}">{tr('Pause daily backups') if state["daily"] else tr('Enable daily backups')}</button>
        <a href="?server=1">{tr('Refresh')}</a></form></section></main>""",
        tr("Server settings")), 422 if error else 200, headers=headers)
