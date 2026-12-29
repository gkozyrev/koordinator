"""Issue project-scoped credentials to the signed-in sponsor."""
import secrets
from datetime import datetime, timedelta, timezone
from html import escape
from time import time

from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from koordinator.dashboard_views import page
from koordinator.i18n import tr
from koordinator.store import CoordinationError
from koordinator.workspace import require, rights

CLIENTS = {"codex": "Codex", "claude": "Claude Code", "cursor": "Cursor", "other": "Other MCP client"}


async def connect(request, directory, org, actor, headers):
    project = request.query_params.get("project", "")
    if project not in org.visible(actor):
        return Response(status_code=403)
    store = org.entries[project]
    if request.method == "POST":
        async with request.form(max_fields=4, max_files=0) as fields:
            try:
                if fields.get("action") == "revoke":
                    login = fields.get("agent", "")
                    with store.connection(write=True) as db:
                        row = db.execute("SELECT * FROM access WHERE login=? AND role='agent' AND sponsor=?",
                                         (login, actor)).fetchone()
                        require(row)
                        store.set_access(db, actor, login, "agent", actor, row["expires"], enabled=False)
                    return RedirectResponse(f"connect?project={project}", 303, headers=headers)
                client = fields.get("client")
                require(fields.get("action") == "create" and client in CLIENTS)
                permanent = fields.get("permanent") == "yes"
                if permanent:
                    expires = None
                elif "expiration" in fields:
                    deadline = datetime.strptime(fields["expiration"], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                    expires = int(deadline.timestamp())
                    require(expires > time())
                else:
                    days = int(fields.get("days", "7"))
                    require(days > 0)
                    expires = int(time()) + days * 86400
                    require(expires <= 253402300799)
                login = f"{client}-{secrets.token_hex(10)}"
                token = directory.grant(org.key, project, login, "agent", sponsor=actor, expires=expires, permanent=permanent)
                return JSONResponse(dict(client=client, project=project, agent=login, expires=expires,
                                         url=f"http://127.0.0.1:{request.url.port}/w/{org.key}/mcp", token=token),
                                    headers={**headers, "Content-Disposition": f'attachment; filename="{login}.json"'})
            except (CoordinationError, ValueError):
                return Response(status_code=403)
    with store.connection() as db:
        allowed = "write" in rights(db, actor)
        agents = db.execute("""SELECT login,expires FROM access WHERE sponsor=? AND role='agent'
                               AND enabled=1 AND (expires IS NULL OR expires>?) ORDER BY expires""", (actor, time())).fetchall()
    rows = "".join(f"""<form method="post" class="ai-row"><span>{escape(login)}<br>
        <small>{tr("Expires") + datetime.fromtimestamp(expiry, timezone.utc).strftime(" %Y-%m-%d %H:%M UTC") if expiry else tr("No expiration")}</small></span>
        <input type="hidden" name="agent" value="{escape(login)}">
        <button class="button secondary" name="action" value="revoke">{tr("Revoke")}</button></form>"""
        for login, expiry in agents)
    options = "".join(f'<label class="template-client"><input type="radio" name="client" value="{key}" {"checked" if key=="codex" else ""}>{tr(name)}</label>'  for key, name in CLIENTS.items())
    setup = f"""<form method="post" data-connect>
        <input type="hidden" name="action" value="create">
        <div class="clients">{options}</div><div class="ai-row">
        <label>{tr("Expiration date")} · UTC<input type="date" name="expiration" min="{datetime.now(timezone.utc).date()+timedelta(days=1)}" value="{datetime.now(timezone.utc).date()+timedelta(days=7)}"></label>
        <label><input type="checkbox" name="permanent" value="yes"> {tr("No expiration")}</label>
        <button class="button primary">{tr("Download connection")}</button></div></form>
        <p hidden data-error role="alert">{tr("Check your project permissions and try again.")}</p>
        <section hidden data-instructions>
        <p>{tr("Run once on macOS or Linux with Python 3. Keep the portal tunnel open while using AI.")}</p>
        <input readonly aria-label="Command"><button class="button secondary" data-copy-link data-done="{tr('Copied')}">{tr('Copy command')}</button>
        <p>{tr("Restart your client and ask it to open the project.")}</p></section>
        <p hidden data-manual>{tr("Use the URL and bearer token from the private file in your MCP client. Keep the tunnel open.")}</p>""" if allowed else tr("Connecting AI requires write access.")
    return HTMLResponse(page(f"""<main class="container ai-connect"><a href="./?project={project}">← {tr('Back to tasks')}</a>
        <h1>{tr('Connect your AI')}</h1><p>{escape(org.title)} · {project} · {escape(actor)}</p>
        <p><a href="./?project={project}&amp;view=memory">{tr("Work contexts")}</a> · {tr("Memory access requires separate delegation.")}</p>
        <section class="panel office-card"><h2>{tr("New connection")}</h2>
        <p>{tr("Your AI can read and write in this project. Keep the downloaded file private.")}</p>{setup}</section>
        <section class="panel office-card"><h2>{tr("Active connections")}</h2>
        {rows or tr("No active connections.")}</section></main>""", tr("Connect your AI")), headers=headers)
