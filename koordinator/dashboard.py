from html import escape
from pathlib import Path
from urllib.parse import quote, urlencode

from pydantic import ValidationError
from starlette.datastructures import UploadFile
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, RedirectResponse, Response

from koordinator.browser_actions import submit
from koordinator.dashboard_views import VIEWS, app_page, is_markdown, page
from koordinator.store import MAX_ATTACHMENT_BYTES, CoordinationError


HEADERS = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": (
        "default-src 'none'; img-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; "
        "form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    ),
    "Referrer-Policy": "same-origin",
}


async def dashboard_asset(request: Request):
    name = request.path_params["asset"]
    if name not in {"app.css", "app.js", "favicon.svg", "mark-accent.svg"}:
        return Response(status_code=404)
    return FileResponse(
        Path(__file__).with_name("assets") / name,
        headers={"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"},
    )


def login_page(invalid=False):
    error = '<p class="flash failure" role="alert">Проверь логин и пароль.</p>' if invalid else ""
    body = f"""
<main class="login">
<aside class="login-brand"><span class="brand-icon" aria-hidden="true"></span><strong>Koordinator</strong>
<p><span lang="en">Your team talks.<br>Your AI agents<br>should too.</span></p></aside>
<section class="login-card">
<h1>Вход</h1>{error}
<form method="post">
<label>Логин<input name="username" autocomplete="username" required maxlength="63"></label>
<label>Пароль<input name="password" type="password" autocomplete="current-password" required maxlength="256"></label>
<button class="button primary">Войти</button>
</form></section></main>"""
    return HTMLResponse(page(body, "Вход", "login-page"), status_code=403 if invalid else 200, headers=HEADERS)


def password_page(user, project, error=""):
    back = "/?" + urlencode({"project": project})
    banner = f'<p class="flash failure" role="alert">{escape(error)}</p>' if error else ""
    body = f"""
<main class="login">
<aside class="login-brand"><span class="brand-icon" aria-hidden="true"></span><strong>Koordinator</strong>
<p>{escape(user)}</p></aside>
<section class="login-card">
<h1>Сменить пароль</h1>{banner}
<form method="post">
<input type="hidden" name="action" value="password">
<label>Текущий пароль<input name="current" type="password" autocomplete="current-password" required maxlength="256"></label>
<label>Новый пароль<input name="replacement" type="password" autocomplete="new-password" required minlength="12" maxlength="256"></label>
<label>Повтори новый пароль<input name="confirmation" type="password" autocomplete="new-password" required minlength="12" maxlength="256"></label>
<button class="button primary">Сохранить</button>
</form><p class="account-back"><a href="{escape(back)}">Вернуться к задачам</a></p></section></main>"""
    return HTMLResponse(page(body, "Смена пароля", "login-page"), status_code=422 if error else 200, headers=HEADERS)


async def dashboard(request: Request, projects, passwords, public_origins, public_users, decision_owners, *, identity=None):
    public = request.headers.get("x-coordination-public") == "1"
    origin = f"{'https' if public else 'http'}://{request.headers.get('host')}"
    if public and origin not in public_origins:
        return Response(status_code=404, headers=HEADERS)
    user = request.session.get("user")
    version = passwords.version(identity or user) if user else None
    if version is None or version != request.session.get("version") or (public and user not in public_users):
        user = None
        request.session.clear()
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
        return Response("Нет доступных проектов.", status_code=403, headers=HEADERS)
    params = request.query_params
    error = ""
    try:
        project, store = projects.select(user, params.get("project", available[0]))
        members = projects.members(project)
        if identity and (params.get("view") == "office" or (form and form.get("action") == "office")):
            from koordinator.office import office
            return office(store, project, projects.title, form, params, HEADERS)
        if form is not None and form.get("action") == "password":
            if await passwords.authenticate(identity or user, form.get("current")) != version:
                return password_page(user, project, "Текущий пароль не подошёл.")
            replacement = form.get("replacement")
            if replacement != form.get("confirmation"):
                return password_page(user, project, "Новые пароли не совпадают.")
            try:
                updated = await passwords.change(identity or user, replacement, version)
            except ValueError as failure:
                return password_page(user, project, str(failure))
            request.session.update(version=updated, notice="Пароль изменён.")
            return RedirectResponse("/?" + urlencode({"project": project}), status_code=303, headers=HEADERS)
        if params.get("account") == "1" and form is None:
            return password_page(user, project)
        task_id = params.get("task")
        attachment_id = params.get("attachment")
        if attachment_id is not None and task_id and form is None:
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
                error = "Проверь поля. ID и области используют латинские буквы, цифры и допустимые знаки. Для MR укажи полную ссылку GitLab."
            except CoordinationError as failure:
                error = str(failure)
            else:
                request.session["notice"] = notice
                return RedirectResponse("/?" + urlencode({"project": project, **destination}),
                                        status_code=303, headers=HEADERS)
    except CoordinationError:
        return Response(status_code=404, headers=HEADERS)

    view = "questions" if question else params.get("view", "tasks")
    if view not in VIEWS:
        view = "tasks"
    snapshot = store.snapshot(user, completed=view == "archive" and detail is None)
    notice = request.session.pop("notice", "")
    navigation_html = ""
    permissions = None
    if identity:
        from koordinator.office import navigation
        navigation_html = navigation(project, projects.title)
        if request.scope.get("org_admin"):
            navigation_html += '<a href="team">Управление доступом</a>'
        permissions = store.permissions()
    body = app_page(project, available, user, snapshot, view, detail, params.get("q", "")[:120],
                    params.get("owner", ""), params.get("status", ""), params.get("edit") == "1", notice, error,
                    question=question, materials=materials, preview=preview, may_close=may_close, members=members,
                    navigation=navigation_html, permissions=permissions)
    return HTMLResponse(body, status_code=422 if error else 200, headers=HEADERS)
