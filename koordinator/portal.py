"""Multi-organization host with an optional HTTPS origin. No legacy credentials or DB discovery."""
import os
import secrets
from urllib.parse import urlsplit

import anyio
from psycopg.errors import UniqueViolation
from contextlib import asynccontextmanager
from html import escape
from time import time

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, Response
from starlette.routing import Route

from koordinator.i18n import localized, tr
from koordinator.dashboard import HEADERS, dashboard, dashboard_asset, login_page, setup_page
from koordinator.dashboard_views import auth_page, menu, workspace_shell
from koordinator.server import create_app
from koordinator.store import CoordinationError
from koordinator.workspace import rights


def portal(directory, port, *, setup=None):
    host = f"127.0.0.1:{port}"
    origin = f"http://{host}"
    public = os.getenv("KOORDINATOR_PUBLIC_URL", "").rstrip("/")
    address = urlsplit(public)
    if public and (not public.startswith("https://") or not address.hostname or
                   address.username is not None or public != f"https://{address.netloc}" or
                   not address.netloc.isascii() or any(c in public for c in " \\\t\n\r")):
        raise ValueError("KOORDINATOR_PUBLIC_URL must be an HTTPS origin")
    hosts = {host.encode()}
    origins = {origin.encode()}
    if public:
        hosts.add(address.netloc.encode())
        origins.add(public.encode())
    accounts = directory.accounts
    sessions = {}
    cookie = f"coordinator_{port}"
    services = {}
    setup_open = bool(setup) and directory.needs_setup()

    async def serve_org(org, *, task_status):
        service, manager = create_app(org, {}, origin + "/mcp", port,
                                      public_url=public + "/mcp" if public else None,
                                      passwords=accounts, workspace=True)
        async with manager.run():
            services[org.key] = service
            task_status.started()
            await anyio.sleep_forever()

    @asynccontextmanager
    async def lifespan(app):
        # Managers must enter and exit their cancel scopes in the same task.
        async with anyio.create_task_group() as group:
            app.state.managers = group
            from koordinator.memory.worker import run_worker
            from koordinator.file_index import run_worker as run_index
            from koordinator.backups import worker as backup_worker
            group.start_soon(backup_worker, directory)
            group.start_soon(run_index, directory)
            group.start_soon(run_worker, directory)
            for org in directory.orgs.values():
                await group.start(serve_org, org)
            try:
                yield
            finally:
                group.cancel_scope.cancel()

    def redirect(path, sid=None):
        response = RedirectResponse(path, 303, headers=HEADERS)
        if sid:
            response.set_cookie(cookie, sid, max_age=28800, httponly=True, samesite="strict", secure=bool(public))
        else:
            response.delete_cookie(cookie)
        return response

    def organization_link(username):
        if directory.server_admin(username):
            return f'<a class="button secondary" href="/?new=organization">+ {tr("New organization")}</a>'
        return ""

    def new_organization(error=""):
        return HTMLResponse(auth_page(tr("New organization"), f"""
            <p>{tr('You will administer this organization and lead its first project.')}</p>
            <form method="post" action="/">
            <label>{tr('Organization name')}<input name="title" required maxlength="100" autofocus></label>
            <p role="alert">{escape(error)}</p>
            <button class="button primary" name="action" value="create_org">{tr('Create')}</button>
            <a href="/">{tr('Cancel')}</a></form>"""), 422 if error else 200, headers=HEADERS)

    async def web(request: Request):
        nonlocal setup_open
        key = request.path_params.get("key")
        sid = request.cookies.get(cookie)
        session = sessions.get(sid)
        if session and (session["until"] <= time() or accounts.version(session["name"]) != session["version"]):
            sessions.pop(sid, None)
            session = None
        if key is None and request.query_params.get("server") == "1":
            if not session:
                return denied()
            from koordinator.server_settings import settings
            try:
                return await settings(request, directory, session["name"], HEADERS)
            except CoordinationError:
                return denied()
        if key is None:
            can_setup = setup_open and secrets.compare_digest(
                request.query_params.get("setup", "").encode(), setup.encode())
            if request.method == "POST":
                async with request.form(max_fields=4, max_files=0) as form:
                    if form.get("action") == "setup":
                        if not can_setup:
                            return Response(status_code=409)
                        title = form.get("title", "").strip()
                        name = form.get("username", "").strip().lower()
                        try:
                            selected = await anyio.to_thread.run_sync(
                                directory.bootstrap, title, name, form.get("password", ""))
                        except ValueError as exc:
                            return setup_page(title, name, str(exc))
                        setup_open = False
                        if not selected:
                            return Response(status_code=409)
                        await app.state.managers.start(serve_org, directory.orgs[selected])
                        sid = secrets.token_urlsafe(32)
                        sessions[sid] = dict(name=name, version=1, until=time()+28800, active=selected, local={})
                        return redirect(f"/w/{selected}/", sid)
                    if form.get("action") == "logout":
                        sessions.pop(sid, None)
                        return redirect("/")
                    if form.get("action") in ("create_org", "switch"):
                        selected = form.get("key")
                        if form.get("action") == "create_org":
                            if not session or not directory.server_admin(session["name"]):
                                return denied()
                            try:
                                selected = directory.create_organization(form.get("title", ""), session["name"])
                            except (CoordinationError, UniqueViolation):
                                return new_organization(tr("Choose a unique organization name."))
                            await app.state.managers.start(serve_org, directory.orgs[selected])
                        if not session or selected not in directory.memberships(session["name"]):
                            return Response(status_code=404)
                        target = form.get("project")
                        if target and target not in directory.orgs[selected].visible(directory.memberships(session["name"])[selected]):
                            return denied()
                        session.update(active=selected, local={})
                        sessions.pop(sid)
                        sid = secrets.token_urlsafe(32)
                        sessions[sid] = session
                        return redirect(f"/w/{selected}/" + (f"?project={target}" if target else ""), sid)
                    name = form.get("username")
                    version = await accounts.authenticate(name, form.get("password"))
                    if version is None:
                        return login_page(True)
                    for old in list(sessions):
                        if sessions[old]["until"] <= time() or old == sid:
                            sessions.pop(old)
                    sid = secrets.token_urlsafe(32)
                    sessions[sid] = dict(name=name, version=version, until=time()+28800, active=None)
                    return redirect("/", sid)
            if not session:
                return setup_page() if can_setup else login_page()
            if request.query_params.get("new") == "organization":
                return new_organization() if directory.server_admin(session["name"]) else denied()
            choices = []
            for key, alias in directory.memberships(session["name"]).items():
                organization = directory.orgs[key]
                projects = " · ".join(escape(name) for name in organization.visible(alias))
                current = ' aria-current="true"' if key == session.get("active") else ""
                choices.append(f'<button name="key" class="button secondary" value="{key}"{current}>'
                               f'<span>{escape(organization.title)}<small>{projects}</small></span></button>')
            buttons = "".join(choices)
            return HTMLResponse(auth_page(tr("My organizations"), f"""
                <p class="muted">{tr('Save changes before switching. Other tabs will lose access.')}</p>
                <form method="post"><input type="hidden" name="action" value="switch">
                {buttons or tr('No organizations available')}</form>
                {organization_link(session['name'])}
                {f'<a href="/?server=1">{tr("Server settings")}</a>' if directory.server_admin(session["name"]) else ''}
                <form method="post"><button class="button" name="action" value="logout">{tr('Sign out')}</button></form>
                """), headers=HEADERS)
        if not session or session.get("active") != key:
            return denied()
        alias = directory.memberships(session["name"]).get(key)
        if not alias:
            return denied()
        org = directory.orgs[key]
        request.scope["org_admin"] = directory.admin(key, alias)
        def decorate(response, section=None):
            if not isinstance(response, HTMLResponse):
                return response
            html = response.body.decode()
            if section:
                available = org.visible(alias)
                if not available:
                    return response
                current = request.query_params.get("project")
                if current not in available:
                    current = available[0]
                side = menu(current, available, alias, section, (org.title, request.scope["org_admin"]))
                side = side.replace('href="/?', 'href="./?').replace('class="project-picker"', 'action="./" class="project-picker"')
                side = side.replace('<form method="post"><button class="logout"', '<form action="/" method="post"><button class="logout"')
                before, start, rest = html.partition('<body class="">')
                content, end, after = rest.rpartition('</body>')
                if start and end:
                    html = before + start + workspace_shell(side, content) + end + after
            else:
                html = html.replace('href="/?', 'href="?')
            switch = f'<a class="switch" href="/">{escape(org.title)} <span>⇄</span></a>'
            if switch in html:
                choices = []
                for other, login in directory.memberships(session["name"]).items():
                    company = directory.orgs[other]
                    buttons = "".join(f'<button name="project" value="{name}">{name}</button>'
                                      for name in company.visible(login))
                    choices.append(f'<form action="/" method="post"><strong>{escape(company.title)}</strong>'
                                   f'<input type="hidden" name="action" value="switch">'
                                   f'<input type="hidden" name="key" value="{other}">{buttons}</form>')
                picker = f'<details class="companies"><summary>{escape(org.title)} ⇄</summary>{"".join(choices)}{organization_link(session["name"])}<a href="/">{tr("Organizations")}</a></details>'
                html = html.replace(switch, picker, 1)
            project = request.query_params.get("project")
            if "<!--project-settings-->" in html and directory.server_admin(session["name"]):
                from koordinator.dashboard_views import icon
                current = ' aria-current="page"' if section == "server" else ""
                server_link = (f'<a href="server?project={project if project in org.entries else ""}"{current}>'
                               f'{icon("access")}<span>{tr("Server settings")}</span></a>')
                html = html.replace("<!--project-settings-->", "<!--project-settings-->" + server_link, 1)
            if project in org.entries and "<!--project-settings-->" in html:
                with org.entries[project].connection() as db:
                    if "manage" in rights(db, alias):
                        from koordinator.dashboard_views import icon
                        current = ' aria-current="page"' if section == "settings" else ""
                        link = (f'<a href="settings?project={project}"{current}>{icon("access")}'
                                f'<span>{tr("Project settings")}</span></a>')
                        html = html.replace("<!--project-settings-->", link, 1)
            return HTMLResponse(html, status_code=response.status_code, headers={
                **HEADERS, "Content-Security-Policy": response.headers["Content-Security-Policy"]})

        if request.url.path.endswith("/connect"):
            from koordinator.connect import connect
            return decorate(await connect(request, directory, org, alias, HEADERS), "connect")
        if request.url.path.endswith("/server"):
            from koordinator.server_settings import settings
            try:
                return decorate(await settings(request, directory, session["name"], HEADERS), "server")
            except CoordinationError:
                return denied()
        if request.url.path.endswith("/settings"):
            from koordinator.office import project_settings
            try:
                return decorate(await project_settings(request, directory, org, alias, HEADERS), "settings")
            except CoordinationError:
                return denied()
        if request.url.path.endswith("/team"):
            if not request.scope["org_admin"]:
                return denied()
            from koordinator.office import manage
            return decorate(await manage(request, directory, org, alias, HEADERS, session["local"]), "team")
        if request.scope["org_admin"] and not org.visible(alias):
            return RedirectResponse(f"/w/{key}/team", 303, headers=HEADERS)
        if "project" not in request.query_params:
            if request.method == "POST":
                return denied()
            from urllib.parse import urlencode
            query = urlencode({**dict(request.query_params), "project": org.visible(alias)[0]})
            return RedirectResponse(f"/w/{key}/?{query}", 303, headers=HEADERS)
        state = session["local"]
        state.update(user=alias, version=session["version"])
        request.scope["session"] = state
        response = await dashboard(request, directory.orgs[key], accounts, set(), set(), {},
                                   identity=session["name"])
        if not state or session.get("active") != key:
            sessions.pop(sid, None)
            return redirect("/")
        session["version"] = state["version"]
        if response.headers.get("location", "").startswith("/?"):
            response.headers["location"] = f"/w/{key}/" + response.headers["location"][1:]
        return decorate(response, "profile" if request.query_params.get("account") == "1" and isinstance(response, HTMLResponse) and b'class="login-card"' in response.body else None)

    async def join(request):
        from koordinator.invite_views import join as join_page
        return await join_page(request, directory, HEADERS)

    def denied():
        link = f'<a class="button secondary" href="/">{tr("Choose organization")}</a>'
        return HTMLResponse(auth_page(tr("Session unavailable"), link), 404, headers=HEADERS)

    app = Starlette(routes=[Route("/", web, methods=["GET", "POST"]),
                            Route("/join/{token}", join, methods=["GET", "POST"]),
                            Route("/w/{key}/", web, methods=["GET", "POST"]),
                            Route("/w/{key}/connect", web, methods=["GET", "POST"]),
                            Route("/w/{key}/server", web, methods=["GET", "POST"]),
                            Route("/w/{key}/settings", web, methods=["GET", "POST"]),
                            Route("/w/{key}/team", web, methods=["GET", "POST"]),
                            Route("/assets/{asset}", dashboard_asset)], lifespan=lifespan)

    async def dispatch(scope, receive, send):
        if scope["type"] == "http":
            path = scope["path"].split("/")
            headers = dict(scope["headers"])
            if headers.get(b"host") not in hosts:
                return await Response(status_code=404)(scope, receive, send)
            if (len(path) == 6 and path[1] == "w" and path[3] == "hook" and scope["method"] == "POST"):
                from koordinator.memory.sources import accept_hook
                data = bytearray()
                async for chunk in Request(scope, receive).stream():
                    if len(data)+len(chunk) > 2**20:
                        return await Response(status_code=413)(scope, receive, send)
                    data.extend(chunk)
                response = await anyio.to_thread.run_sync(accept_hook, directory, path, headers, bytes(data))
                return await response(scope, receive, send)
            if len(path) == 4 and path[1] == "w" and path[3] == "mcp":
                service = services.get(path[2])
                if not service:
                    return await Response(status_code=401)(scope, receive, send)
                from koordinator.diagnostics import observe
                return await observe(directory.orgs[path[2]], service,
                                     dict(scope, path="/mcp", raw_path=b"/mcp"), receive, send)
            if scope["method"] == "POST" and headers.get(b"origin") not in origins:
                return await Response(status_code=403)(scope, receive, send)
            if public:
                headers[b"host"] = address.netloc.encode()
                scope = dict(scope, scheme="https", headers=list(headers.items()))
        return await app(scope, receive, send)

    return localized(dispatch)
