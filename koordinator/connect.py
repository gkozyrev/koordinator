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
                                         url=str(request.base_url) + f"w/{org.key}/mcp", token=token),
                                    headers=headers)
            except (CoordinationError, ValueError):
                return Response(status_code=403)
    with store.connection() as db:
        allowed = "write" in rights(db, actor)
        agents = db.execute("""SELECT login,expires FROM access WHERE sponsor=? AND role='agent'
                               AND enabled=1 AND (expires IS NULL OR expires>?) ORDER BY expires""", (actor, time())).fetchall()
    with directory.path.connection() as db:
        activity = {r["login"]: r for r in db.execute(
            "SELECT a.login,m.last_seen,m.requests,m.failures,m.failed_at,m.last_error FROM agent a "
            "LEFT JOIN mcp_activity m USING (org,login) WHERE a.org=? AND a.login=ANY(?)",
            (org.key, [login for login, _ in agents]))} if agents else {}

    def diagnostics(login):
        item = activity.get(login)
        if not item or not allowed:
            return tr("Check your project permissions and try again.")
        if not item["last_seen"]:
            return tr("No MCP requests yet. Ask your AI to run project_overview.")
        def utc(value):
            return value.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        result = (f'{tr("Last request")} · {utc(item["last_seen"])}<br>'
                  f'{tr("MCP requests")} · {item["requests"]} · {tr("Errors")} · {item["failures"]}')
        if item["failed_at"]:
            result += f'<br>{tr("Last error")} · {escape(item["last_error"])} · {utc(item["failed_at"])}'
        return result

    rows = "".join(f"""<form method="post" class="ai-row"><span>{escape(login)}<br>
        <small>{tr("Expires") + datetime.fromtimestamp(expiry, timezone.utc).strftime(" %Y-%m-%d %H:%M UTC") if expiry else tr("No expiration")}</small><br><small>{diagnostics(login)}</small></span>
        <input type="hidden" name="agent" value="{escape(login)}">
        <button class="button secondary" name="action" value="revoke">{tr("Revoke")}</button></form>"""
        for login, expiry in agents)
    options = "".join(f'<label class="template-client"><input type="radio" name="client" value="{key}" {"checked" if key=="codex" else ""}>{tr(name)}</label>'  for key, name in CLIENTS.items())
    setup = f"""<form method="post" data-connect>
        <input type="hidden" name="action" value="create">
        <div class="clients">{options}</div><div class="ai-row">
        <label>{tr("Expiration date")} · UTC<input type="date" name="expiration" min="{datetime.now(timezone.utc).date()+timedelta(days=1)}" value="{datetime.now(timezone.utc).date()+timedelta(days=7)}"></label>
        <label><input type="checkbox" name="permanent" value="yes"> {tr("No expiration")}</label>
        <button class="button primary">{tr("Create API key")}</button></div></form>
        <p hidden data-error role="alert">{tr("Check your project permissions and try again.")}</p>
        <section hidden data-instructions>
        <p>{tr("Copy the key now. It will only be shown once.")}</p>
        <label>MCP URL<input readonly data-url></label>
        <button type="button" class="button secondary" data-copy-field="url" data-done="{tr('Copied')}">{tr('Copy URL')}</button>
        <label>{tr("API key")}<input type="password" autocomplete="off" readonly data-key></label>
        <button type="button" class="button secondary" data-copy-field="key" data-done="{tr('Copied')}">{tr('Copy key')}</button>
        <p>{tr("Use the URL and key for Bearer authentication.")} <strong data-guide></strong></p>
        <button type="button" class="button primary" data-copy-field="config" data-done="{tr('Copied')}">{tr('Copy configuration')}</button>
        <button type="button" class="button secondary" data-hide-key>{tr("Hide key")}</button>
        </section>""" if allowed else tr("Connecting AI requires write access.")
    return HTMLResponse(page(f"""<main class="container ai-connect"><a href="./?project={project}">← {tr('Back to tasks')}</a>
        <h1>{tr('Connect your AI')}</h1><p>{escape(org.title)} · {project} · {escape(actor)}</p>
        <p><a href="./?project={project}&amp;view=memory">{tr("Work contexts")}</a> · {tr("Memory access requires separate delegation.")}</p>
        <section class="panel office-card"><h2>{tr("New connection")}</h2>
        <p>{tr("Your AI can read and write in this project. Keep the key and configuration private.")}</p>{setup}</section>
        <section class="panel office-card"><h2>{tr("Active connections")}</h2>
        <p class="muted">{tr("Activity covers authenticated requests across projects using the same key.")}</p>
        <div class="key-check"><a class="button secondary" href="connect?project={project}&amp;check=1">{tr("Check access")}</a>
        {tr("Project and key access verified.") if request.query_params.get("check") and agents and allowed and len(activity)==len(agents) else ""}</div>
        {rows or tr("No active connections.")}</section></main>""", tr("Connect your AI")), headers=headers)
