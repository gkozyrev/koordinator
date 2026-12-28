"""Loopback-only multi-organization host. No legacy credentials or DB discovery."""
import secrets
from contextlib import AsyncExitStack, asynccontextmanager
from html import escape
from pathlib import Path
from time import time

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from starlette.routing import Route

from koordinator.dashboard import HEADERS, dashboard, login_page
from koordinator.dashboard_views import page
from koordinator.server import create_app


def portal(directory, port):
    host = f"127.0.0.1:{port}"
    origin = f"http://{host}"
    accounts = directory.accounts
    sessions = {}
    cookie = f"coordinator_{port}"
    services = {key: create_app(org, {}, origin + "/mcp", port, passwords=accounts, workspace=True)
                for key, org in directory.orgs.items()}

    @asynccontextmanager
    async def lifespan(app):
        async with AsyncExitStack() as stack:
            for _, manager in services.values():
                await stack.enter_async_context(manager.run())
            yield

    def redirect(path, sid=None):
        response = RedirectResponse(path, 303, headers=HEADERS)
        if sid:
            response.set_cookie(cookie, sid, max_age=28800, httponly=True, samesite="strict")
        else:
            response.delete_cookie(cookie)
        return response

    async def web(request: Request):
        key = request.path_params.get("key")
        sid = request.cookies.get(cookie)
        session = sessions.get(sid)
        if session and (session["until"] <= time() or accounts.version(session["name"]) != session["version"]):
            sessions.pop(sid, None)
            session = None
        if key is None:
            if request.method == "POST":
                async with request.form(max_fields=4, max_files=0) as form:
                    if form.get("action") == "logout":
                        sessions.pop(sid, None)
                        return redirect("/")
                    if form.get("action") == "switch":
                        selected = form.get("key")
                        if not session or selected not in directory.memberships(session["name"]):
                            return Response(status_code=404)
                        session.update(active=selected, local={})
                        sessions.pop(sid)
                        sid = secrets.token_urlsafe(32)
                        sessions[sid] = session
                        return redirect(f"/w/{selected}/", sid)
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
                return login_page()
            buttons = "".join(
                f'<button name="key" class="button primary" value="{k}">{escape(directory.orgs[k].title)}</button>'
                for k in directory.memberships(session["name"]))
            return HTMLResponse(page(f"""
                <main class="login"><aside class="login-brand"><strong>Koordinator</strong>
                <p>Перед переключением сохраните изменения. Старые вкладки потеряют доступ.</p></aside>
                <section class="login-card"><h1>Мои организации</h1>
                <form method="post"><input type="hidden" name="action" value="switch">
                {buttons or 'Нет доступных организаций'}</form>
                <form method="post"><button class="button" name="action" value="logout">Выйти</button></form>
                </section></main>""", "Организации", "login-page"), headers=HEADERS)
        if not session or session.get("active") != key:
            return denied()
        alias = directory.memberships(session["name"]).get(key)
        if not alias:
            return denied()
        org = directory.orgs[key]
        request.scope["org_admin"] = directory.admin(key, alias)
        if request.url.path.endswith("/team"):
            if not request.scope["org_admin"]:
                return denied()
            from koordinator.office import manage
            return await manage(request, directory, org, alias, HEADERS)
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
        if isinstance(response, HTMLResponse):
            return HTMLResponse(response.body.decode().replace('href="/?', 'href="?'),
                                status_code=response.status_code, headers=HEADERS)
        return response

    def denied():
        return HTMLResponse(page('<main class="login-card"><h1>Сессия недоступна</h1>'
                                 '<a href="/">Выбрать организацию</a></main>'), 404, headers=HEADERS)

    async def asset(request):
        name = request.path_params["name"]
        if name not in ("app.js", "app.css"):
            return Response(status_code=404)
        return FileResponse(Path(__file__).parent / "assets" / name)

    app = Starlette(routes=[Route("/", web, methods=["GET", "POST"]),
                            Route("/w/{key}/", web, methods=["GET", "POST"]),
                            Route("/w/{key}/team", web, methods=["GET", "POST"]),
                            Route("/assets/{name}", asset)], lifespan=lifespan)

    async def dispatch(scope, receive, send):
        if scope["type"] == "http":
            path = scope["path"].split("/")
            headers = dict(scope["headers"])
            if headers.get(b"host") != host.encode():
                return await Response(status_code=404)(scope, receive, send)
            if len(path) == 4 and path[1] == "w" and path[3] == "mcp":
                service = services.get(path[2])
                if not service:
                    return await Response(status_code=401)(scope, receive, send)
                return await service[0](dict(scope, path="/mcp", raw_path=b"/mcp"), receive, send)
            if scope["method"] == "POST" and headers.get(b"origin") != origin.encode():
                return await Response(status_code=403)(scope, receive, send)
        return await app(scope, receive, send)

    return dispatch
