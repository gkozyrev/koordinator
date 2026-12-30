"""Authenticated Drive routes inside the organization portal."""
from html import escape
from itertools import groupby
from urllib.parse import quote, urlencode, urlsplit

from anyio import to_thread
from starlette.datastructures import UploadFile
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response, StreamingResponse

from koordinator import drive, file_index
from koordinator.file_access import origins
from koordinator.authorization import require
from koordinator.dashboard_views import link, menu, page
from koordinator.i18n import tr
from koordinator.storage import Storage, default, profiles, select_default
from koordinator.store import CoordinationError


def size_label(value):
    for unit in ("B", "KiB", "MiB", "GiB"):
        if value < 1024:
            return f"{value:g} {unit}"
        value /= 1024
    return f"{value:.2f} TiB"


IMAGES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}


def image_type(path):
    return IMAGES.get(path.rpartition(".")[2].lower())


def file_response(store, identifier, headers, preview):
    item = drive.lookup(store, identifier)
    storage = Storage(store.path, item["backend"])
    key = item["object_key"]
    storage.check(key)
    name = quote(item["path"].split("/")[-1], safe="")
    disposition = f"attachment; filename*=UTF-8''{name}"
    restricted = item["origin"].split(":")[0] in ("personal", "context", "record", "result")
    if preview or (storage.remote and restricted):
        media = image_type(item["path"]) if preview else "application/octet-stream"
        require(media)

        def chunks():
            with storage.read(key) as stream:
                while data := stream.read(256 * 1024):
                    yield data

        response_headers = {**headers, "Content-Security-Policy": "default-src 'none'; sandbox"}
        if not preview:
            response_headers["Content-Disposition"] = disposition
        return StreamingResponse(chunks(), media_type=media, headers=response_headers)
    if storage.remote:
        return RedirectResponse(storage.download(key, disposition), headers=headers)
    path = storage.root / key
    require(path.is_file(), "Storage unavailable")
    return FileResponse(path, media_type="application/octet-stream",
                        headers={**headers, "Content-Disposition": disposition})


def processing_form(current):
    rows = []
    for fmt in file_index.FORMATS:
        def toggle(field):
            checked = "checked" if fmt in current[field] else ""
            return f'<input type="checkbox" name="{field}" value="{fmt}" {checked} aria-label="{field} {fmt}">'
        ai = toggle("ai") if fmt != "zip" else "—"
        rows.append(f'<tr><td>{fmt.upper()}</td><td>{toggle("formats")}</td><td>{ai}</td></tr>')
    return f"""<details class="drive-policy"><summary>{tr('File processing')}</summary>
        <form method="post"><small>{tr('AI runs only on author request. Settings apply to this project.')}</small>
        <table><thead><tr><th>{tr('Format')}</th><th>{tr('Enable')}</th><th>AI</th></tr></thead>
        <tbody>{"".join(rows)}</tbody></table>
        <button class="button secondary" name="action" value="processing">{tr('Save')}</button></form></details>"""


def file_details(v, current, store, project):
    source = v["origin"].split(":")[0]
    fmt = file_index.kind(v["path"])
    identifier = v["id"]
    tags = [source, fmt, v["author"], *v["inherited"], *v["tags"]]
    label = " ".join("#" + escape(t) for t in dict.fromkeys(tags) if t)
    parts = [f'<small>{escape(tr(v["source"]) if source in ("personal", "project") else v["source"])} · {label}</small>']
    if v["structure"] or v["description"]:
        parts.append(f'<p>{escape(v["structure"])} {escape(v["description"])}</p>')
    parts.append(f'<small>{escape(tr(v["state"]))}</small>')
    if v["state"] in ("ready", "partial", "AI failed"):
        parts.append(f'<a href="{link(project, view="drive", text=identifier)}">{tr("Read text")}</a>')
        if fmt == "text" and source in ("personal", "project", "task", "document") and v["path"].lower().endswith((".txt", ".md", ".markdown")):
            parts.append(f"""<details><summary>{tr("Add to knowledge base")}</summary><form method="post">
                <input type="hidden" name="id" value="{identifier}">
                <label>{tr("This copy will be visible to all project members.")}
                <input required name="title" maxlength="160" placeholder="{tr('Title')}"></label>
                <button class="button secondary" name="action" value="knowledge">{tr("Create project draft")}</button>
                </form></details>""")
    if v["author"] == store.user and fmt in current["ai"] and fmt in current["formats"]:
        parts.append(f"""<form method="post"><input type="hidden" name="id" value="{identifier}">
            <button class="button secondary" name="action" value="analyze">{tr("Send to AI for tags")}</button></form>""")
    return '<div class="drive-info">' + "".join(parts) + "</div>"


def render(store, project, organization, available, admin, params, headers):
    query = params.get("q", "")
    number = int(params.get("page", 1))
    require(1 <= number <= 2**31)
    focus = params.get("focus", "")
    items, totals, more = drive.catalog(store, query, (number - 1) * drive.PAGE_SIZE, focus=focus)
    links = [f'<a href="{link(project, view="drive")}">{tr("All files")}</a>'] if focus else []
    for target, label in ((number - 1, "Previous"), (number + 1, "Next")):
        if target > 0 and (target < number or more):
            href = link(project, view="drive", q=query, page=target)
            links.append(f'<a href="{href}">{tr(label)}</a>')
    active = default(store.path)
    settings = ""
    if admin:
        options = "".join(f'<option value="{name}" {"selected" if name == active else ""}>'
                          f'{name} · {size_label(totals.get(name, 0))}</option>' for name in ["local", *profiles(store.path)])
        settings = f"""<form method="post" class="drive-row drive-settings">
          <label>{tr('Default storage for this organization')}<select name="backend">{options}</select></label>
          <button class="button secondary" name="action" value="storage">{tr('Check and select')}</button></form>"""
    with store.connection() as db:
        current = file_index.policy(db)
        choices = origins(db, store.user, write=True)
    if "manage" in store.permissions():
        settings += processing_form(current)
    targets = []
    for value, (title, _) in choices.items():
        kind = value.split(":")[0]
        label = tr(title) if kind in ("personal", "project") else f"{kind} · {title}"
        targets.append(f'<option value="{escape(value)}">{escape(label)}</option>')
    rows = []
    for (path, _), group in groupby(items, key=lambda x: (x["path"], x["origin"])):
        versions = []
        for v in group:
            task = (f'<a href="{link(project, task=v["task_id"])}">{escape(v["task_id"])}</a>'
                    if v["task_id"] else "")
            url = "?" + urlencode({"project": project, "view": "drive", "file": v["id"]})
            image = image_type(path)
            label = path.split("/")[-1].replace("[", r"\[").replace("]", r"\]")
            if v["origin"].split(":")[0] in ("personal", "context", "record", "result"):
                label = tr("File")
            markdown = f"![{label}]({url}&preview=1)" if image else f"[{label}]({url})"
            preview = (f'<details><summary>{tr("Preview")}</summary>'
                       f'<img loading="lazy" src="{escape(url)}&amp;preview=1" alt="{escape(label)}"></details>'
                       if image else "")
            versions.append(f"""<div class="drive-row drive-version"><a href="{link(project, view='drive', file=v['id'])}">
                {tr('Download')} v{v['version']}</a> <small>{size_label(v['size'])} · {escape(v['backend'])}
                · {escape(v['author'])} · {escape(v['created'][:10])}</small>{task}
                <button class="button secondary" type="button" data-copy-markdown="{escape(markdown)}"
                  data-copied="{tr('Copied')}">{tr('Copy Markdown')}</button>{preview}{file_details(v, current, store, project)}</div>""")
        history = (f'<details><summary>{tr("Previous versions")} ({len(versions)-1})</summary>'
                   f'{"".join(versions[1:])}</details>' if len(versions)>1 else "")
        rows.append(f'<article class="drive-file"><strong>{escape(path)}</strong>{versions[0]}{history}</article>')
    side = menu(project, available, store.user, "drive", (organization.title, admin))
    body = f"""<main class="container drive">
      <div class="page-heading"><h1>{tr('Drive')}</h1><small>{size_label(sum(totals.values()))} · {escape(active)}</small></div>
      {settings}
      <form class="drive-row" data-edit data-drive method="post" enctype="multipart/form-data">
        <input type="hidden" name="action" value="upload">
        <label>{tr('Who can see this file?')}<select name="origin">{"".join(targets)}</select></label>
        <label>{tr('Folder')}<input name="folder" placeholder="Brand/Logos"></label>
        <input required type="file" name="file">
        <button class="button primary">{tr('Upload')}</button>
        <output hidden role="alert">{tr('Upload failed. Check storage and try again.')}</output>
      </form>
      <small>{tr('Upload the same filename in the same folder to add a version.')}</small>
      <form class="drive-row drive-search" method="get">
        <input type="hidden" name="project" value="{escape(project)}"><input type="hidden" name="view" value="drive">
        <input type="search" name="q" value="{escape(query)}" aria-label="{tr('Search files')}" placeholder="{tr('Search files')}">
        <button class="button secondary">{tr('Search')}</button>
      </form>{"".join(rows) or tr("No matches")}<div class="drive-row">{" ".join(links)}</div></main>"""
    if active != "local":
        url = urlsplit(profiles(store.path).get(active, {}).get("endpoint", ""))
        if url.scheme in ("https", "http") and url.hostname:
            origin = f"{url.scheme}://{url.hostname}" + (f":{url.port}" if url.port else "")
            policy = headers["Content-Security-Policy"].replace("connect-src 'self'", f"connect-src 'self' {origin}")
            headers = {**headers, "Content-Security-Policy": policy}
    return HTMLResponse(page(body, tr("Drive"), navigation=side), headers=headers)


async def view(request, projects, user, available, headers):
    params = request.query_params
    admin = request.scope.get("org_admin")
    try:
        project, store = projects.select(user, params["project"])
        run = to_thread.run_sync
        if request.method in ("GET", "HEAD"):
            if "text" in params:
                item = await run(drive.read_index, store, params["text"])
                return Response(item["body"], media_type="text/plain", headers=headers)
            if "file" in params:
                return await run(file_response, store, params["file"], headers, params.get("preview") == "1")
            return await run(render, store, project, projects, available, admin, params, headers)
        require("files" in store.permissions())
        async with request.form(max_files=1, max_fields=24) as form:
            action = form["action"]
            if action == "processing":
                await run(file_index.configure, store, form.getlist("formats"), form.getlist("ai"))
            elif action == "analyze":
                await run(file_index.request_analysis, store, form["id"])
            elif action == "knowledge":
                doc = await run(drive.to_knowledge, store, form["id"], form["title"])
                return RedirectResponse(f"?project={project}&view=office&section=documents&doc={doc}", 303, headers=headers)
            elif action == "storage":
                require(admin)
                await run(select_default, store.path, user, form["backend"])
            elif action == "prepare":
                result = await run(drive.prepare, store, form["path"], int(form["size"]), form.get("origin"))
                return JSONResponse(result, headers=headers)
            elif action == "finish":
                identifier = await run(drive.finish, store, form["key"])
                return JSONResponse({"id": identifier}, headers=headers)
            else:
                file = form["file"]
                require(action == "upload" and isinstance(file, UploadFile) and file.filename)
                path = "/".join(filter(None, (form.get("folder", "").strip("/"), file.filename)))
                identifier = await run(drive.upload, store, path, file.file, file.size, form.get("origin"))
                if request.headers.get("accept") == "application/json":
                    return JSONResponse({"id": identifier}, headers=headers)
        return RedirectResponse(f"?project={project}&view=drive", 303, headers=headers)
    except (CoordinationError, KeyError, ValueError, TypeError, AttributeError) as exc:
        message = str(exc) if isinstance(exc, CoordinationError) else "Check the fields"
        return Response(tr(message), status_code=400, media_type="text/plain", headers=headers)
