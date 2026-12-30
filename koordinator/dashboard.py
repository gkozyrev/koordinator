from html import escape
from pathlib import Path
from urllib.parse import quote, urlencode

from pydantic import ValidationError
from starlette.datastructures import UploadFile
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, RedirectResponse, Response

from koordinator.i18n import tr
from koordinator.browser_actions import submit
from koordinator.dashboard_views import VIEWS, app_page, is_markdown, page
from koordinator.store import MAX_ATTACHMENT_BYTES, CoordinationError


HEADERS = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": (
        "default-src 'none'; font-src 'self'; img-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; "
        "form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    ),
    "Referrer-Policy": "same-origin",
}


async def dashboard_asset(request: Request):
    name = request.path_params["asset"]
    if name not in {"app.css", "app.js", "workspace.css", "workspace.js", "favicon.svg", "mark-accent.svg", "logo-light.svg",
                    "plex-latin.woff2", "plex-cyrillic.woff2", "plex-OFL.txt"}:
        return Response(status_code=404)
    return FileResponse(
        Path(__file__).with_name("assets") / name,
        headers={"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"},
    )


def setup_page(title="", username="", error=""):
    alert = f'<p class="flash failure" role="alert">{escape(tr(error))}</p>' if error else ""
    body = f"""
<main class="login">
<aside class="login-brand"><strong>Koordinator</strong>
<p>{tr('Your first project and admin account will be ready when you sign in.')}</p></aside>
<section class="login-card">
<h1>{tr('Create your workspace')}</h1>{alert}
<form method="post">
<input type="hidden" name="action" value="setup">
<label>{tr('Workspace name')}<input name="title" value="{escape(title)}" autocomplete="organization" required maxlength="100"></label>
<label>{tr('Username')}<input name="username" value="{escape(username)}" autocomplete="username" autocapitalize="none" required maxlength="63"></label>
<label>{tr('Password')}<input name="password" type="password" autocomplete="new-password" required minlength="12" maxlength="256" placeholder="{tr('At least 12 characters')}"></label>
<button class="button primary">{tr('Create workspace')}</button>
</form></section></main>"""
    return HTMLResponse(page(body, tr('Create your workspace'), "login-page"),
                        status_code=422 if error else 200, headers=HEADERS)


def login_page(invalid=False):
    error = f'<p class="flash failure" role="alert">{tr('Check your username and password.')}</p>' if invalid else ""
    body = f"""
<main class="login">
<aside class="login-brand"><span class="brand-icon" aria-hidden="true"></span><strong>Koordinator</strong>
<p>{tr('Shared tasks.')}<br>{tr('Shared decisions.')}</p></aside>
<section class="login-card">
<h1>{tr('Sign in')}</h1>{error}
<form method="post">
<label>{tr('Username')}<input name="username" autocomplete="username" required maxlength="63"></label>
<label>{tr('Password')}<input name="password" type="password" autocomplete="current-password" required maxlength="256"></label>
<button class="button primary">{tr('Log in')}</button>
</form></section></main>"""
    return HTMLResponse(page(body, tr('Sign in'), "login-page"), status_code=403 if invalid else 200, headers=HEADERS)


def password_page(user, project, error=""):
    back = "/?" + urlencode({"project": project})
    banner = f'<p class="flash failure" role="alert">{escape(error)}</p>' if error else ""
    body = f"""
<main class="login">
<aside class="login-brand"><span class="brand-icon" aria-hidden="true"></span><strong>Koordinator</strong>
<p>{escape(user)}</p></aside>
<section class="login-card">
<h1>{tr('Change password')}</h1>{banner}
<form method="post">
<input type="hidden" name="action" value="password">
<label>{tr('Current password')}<input name="current" type="password" autocomplete="current-password" required maxlength="256"></label>
<label>{tr('New password')}<input name="replacement" type="password" autocomplete="new-password" required minlength="12" maxlength="256"></label>
<label>{tr('Repeat new password')}<input name="confirmation" type="password" autocomplete="new-password" required minlength="12" maxlength="256"></label>
<button class="button primary">{tr('Save')}</button>
</form><p class="account-back"><a href="{escape(back)}">{tr('Back to tasks')}</a></p></section></main>"""
    if project:
        body = f'<main class="container profile-page"><h1>{tr("My profile")}</h1><p>{escape(user)} · {escape(project)}</p><section class="login-card">' + body.split('<section class="login-card">', 1)[1]
    return HTMLResponse(page(body, tr('Change your password'), "" if project else "login-page"), status_code=422 if error else 200, headers=HEADERS)


async def dashboard(request: Request, projects, passwords, public_origins, public_users, decision_owners, *, identity=None):
    public = request.headers.get("x-coordination-public") == "1"
    origin = f"{'https' if public else 'http'}://{request.headers.get('host')}"
    if identity and not public:
        # The organization portal validates the host and sets the configured HTTPS scheme.
        origin = f"{request.url.scheme}://{request.headers.get('host')}"
    if public and origin not in public_origins:
        return Response(status_code=404, headers=HEADERS)
    user = request.session.get("user")
    version = passwords.version(identity or user) if user else None
    if version is None or version != request.session.get("version") or (public and user not in public_users):
        user = None
        request.session.clear()
    if identity and user and request.query_params.get("view") == "drive":
        from koordinator.drive_view import view
        return await view(request, projects, user, projects.visible(user), HEADERS)
    form = None
    if request.method == "POST":
        if request.headers.get("origin") != origin:
            return Response(status_code=403, headers=HEADERS)
        async with request.form(max_files=1, max_fields=24, max_part_size=256 * 1024) as received:
            form = dict(received)
            file = form.pop("file", None)
            if form.get("action") == "attachment" and user and isinstance(file, UploadFile):
                media_type = (file.content_type or "application/octet-stream").split(";", 1)[0]
                form.update(name=file.filename, media_type=media_type,
                            content=await file.read(MAX_ATTACHMENT_BYTES + 1))
        if form.get("action") == "logout":
            request.session.clear()
            return RedirectResponse("/", status_code=303, headers=HEADERS)
        if identity and not form.get("action"):
            return Response(status_code=403, headers=HEADERS)
        if not form.get("action"):
            name = form.get("username")
            if isinstance(name, str):
                name = name.strip()
            authenticated = await passwords.authenticate(name, form.get("password"))
            if authenticated is None or (public and name not in public_users):
                return login_page(invalid=True)
            request.session.clear()
            request.session.update(user=name, version=authenticated)
            return RedirectResponse("/" + (f"?{request.url.query}" if request.url.query else ""),
                                    status_code=303, headers=HEADERS)

    if not user:
        return login_page() if form is None else Response(status_code=401, headers=HEADERS)

    available = projects.visible(user)
    if not available:
        return Response(tr('No projects available.'), status_code=403, headers=HEADERS)
    params = request.query_params
    error = ""
    try:
        project, store = projects.select(user, params.get("project", available[0]))
        if identity and params.get("view") == "ai":
            from koordinator.ai_view import view
            return view(store, project, projects, available, request.scope.get("org_admin"), form, HEADERS)
        members = projects.members(project)
        if identity and form and form.get("action") == "document_preview":
            from koordinator.dashboard_views import MARKDOWN
            content = form.get("text", "")
            if not isinstance(content, str) or len(content) > 8000:
                return Response(status_code=422, headers=HEADERS)
            return Response(MARKDOWN.render(content), media_type="text/plain", headers={**HEADERS, "X-Document-Preview": "1"})
        if identity and params.get("view") == "search" and (form is None or form.get("action") == "search"):
            from koordinator.library_view import search_page
            query = (form or {}).get("query", "")
            return HTMLResponse(search_page(store, project, available, (projects.title, request.scope.get("org_admin")),
                                            query if isinstance(query, str) else ""), headers=HEADERS)
        if identity and (params.get("view") == "memory" or (form and form.get("action") == "memory")):
            from koordinator.memory.interfaces import view
            return view(store, project, projects.title, form, HEADERS, available, request.scope.get("org_admin"), params, projects)
        if identity and (params.get("view") == "office" or (form and form.get("action") == "office")):
            from koordinator.office import office
            return office(store, project, projects.title, form, params, HEADERS, available, request.scope.get("org_admin"))
        if form is not None and form.get("action") == "password":
            if await passwords.authenticate(identity or user, form.get("current")) != version:
                return password_page(user, project, tr('Incorrect current password.'))
            replacement = form.get("replacement")
            if replacement != form.get("confirmation"):
                return password_page(user, project, tr('New passwords do not match.'))
            try:
                updated = await passwords.change(identity or user, replacement, version)
            except ValueError as failure:
                return password_page(user, project, str(failure))
            request.session.update(version=updated, notice=tr('Password changed.'))
            return RedirectResponse("/?" + urlencode({"project": project}), status_code=303, headers=HEADERS)
        if params.get("account") == "1" and form is None:
            return password_page(user, project)
        task_id = params.get("task")
        attachment_id = params.get("attachment")
        if attachment_id is not None and task_id and form is None:
            if identity:
                from anyio import to_thread
                from koordinator.drive import attachment_version
                from koordinator.drive_view import file_response
                ref = attachment_version(store, task_id, attachment_id)
                if ref:
                    return await to_thread.run_sync(file_response, store, ref, HEADERS, False)
            attachment = store.attachment(task_id, attachment_id)
            filename = quote(attachment["name"], safe="")
            return Response(
                attachment["content"], media_type="application/octet-stream",
                headers={**HEADERS, "Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
            )
        detail = store.snapshot(user, task_id) if task_id else None
        question = None
        materials = []
        preview = None
        question_id = params.get("question")
        if question_id is not None:
            if len(question_id) > 18 or not question_id.isascii() or not question_id.isdecimal():
                return Response(status_code=404, headers=HEADERS)
            question = store.question(int(question_id))
            materials = store.linked_materials(question)
            preview_id = params.get("preview")
            if preview_id is not None:
                for task in materials:
                    if any(item["id"] == preview_id and is_markdown(item) for item in task["attachments"]):
                        preview = store.attachment(task["id"], preview_id)
                        preview["task_id"] = task["id"]
                        break
                if preview is None:
                    return Response(status_code=404, headers=HEADERS)
        may_close = decision_owners.get(project) == user
        if form is not None:
            try:
                destination, notice = submit(store, user, form, members=members, may_close=may_close)
            except ValidationError:
                error = tr('Check the fields. Use Latin letters, digits and supported symbols for IDs and areas. Enter a full GitLab merge request URL.')
            except CoordinationError as failure:
                error = tr(str(failure))
            else:
                if identity and form.get("inbox") and form.get("action") in ("reply", "close"):
                    destination = {"view": "inbox"}
                request.session["notice"] = notice
                return RedirectResponse("/?" + urlencode({"project": project, **destination}),
                                        status_code=303, headers=HEADERS)
    except CoordinationError:
        return Response(status_code=404, headers=HEADERS)

    default = "inbox" if identity and not any(k in params for k in ("q", "owner", "status")) else "tasks"
    view = "questions" if question else "tasks" if detail else params.get("view", default)
    if view not in VIEWS or (view == "inbox" and not identity):
        view = "tasks"
    snapshot = store.inbox() if view == "inbox" else store.snapshot(user, completed=view == "archive")
    if view == "decisions" and not detail:
        snapshot["questions"] = store.decisions()
    if view == "overlaps" and not detail:
        snapshot["decisions"] = store.decisions()
    notice = request.session.pop("notice", "")
    organization = None
    permissions = None
    if identity:
        organization = (projects.title, request.scope.get("org_admin"))
        permissions = store.permissions()
        if detail:
            detail["review"] = store.has_run(task_id)
    body = app_page(project, available, user, snapshot, view, detail, params.get("q", "")[:120],
                    params.get("owner", ""), params.get("status", ""), params.get("edit") == "1", notice, error,
                    question=question, materials=materials, preview=preview, may_close=may_close, members=members,
                    organization=organization, permissions=permissions, focus=params.get("focus"))
    return HTMLResponse(body, status_code=422 if error else 200, headers=HEADERS)
