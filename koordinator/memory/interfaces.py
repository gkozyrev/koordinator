"""Generate typed tools and HTML controls from the same command schemas."""
from html import escape
from typing import Any
from secrets import token_hex
from urllib.parse import urlencode

from pydantic import ValidationError
from starlette.responses import HTMLResponse, RedirectResponse

from koordinator.dashboard_views import menu, page
from koordinator.i18n import tr
from koordinator.schemas import ProjectId
from koordinator.store import CoordinationError
from .commands import COMMANDS, execute
from .knowledge import OrganizationSearch


def register(server, projects, actor, read_only):
    def install(name, model, write):
        def tool(project: ProjectId, request: model) -> dict[str, Any]:
            return execute(projects.select(actor(), project)[1], name, request)
        tool.__doc__ = model.__doc__
        server.tool(name="memory_" + name, structured_output=True,
                    annotations=None if write else read_only)(tool)

    @server.tool(structured_output=True, annotations=read_only)
    def memory_search_projects(request: OrganizationSearch) -> dict[str, Any]:
        """Search visible projects on this organization's connection. Never crosses organizations."""
        return request.run(projects, actor())

    for name, (model, _, write) in COMMANDS.items():
        install(name, model, write)


def e(value):
    return escape(str(value))


def text(label):
    return e(tr(label.replace("_", " ").capitalize()))


def control(field, spec, required, values):
    value = values.get(field, spec.get("default"))
    attrs = f'name="{field}"' + (" required" if required and spec.get("type") != "array" else "")
    if "enum" in spec:
        options = "".join(f'<option value="{e(x)}" {"selected" if x == value else ""}>{text(x)}</option>'
                          for x in spec["enum"])
        html = f'<select {attrs}>{options}</select>'
    elif spec.get("type") == "array":
        html = f'<input {attrs} value="{e(", ".join(value or []))}" placeholder="{tr("Comma-separated")}">'
    elif spec.get("type") == "boolean":
        html = f'<input type="checkbox" {attrs} value="true" {"checked" if value else ""}>'
    elif spec.get("maxLength", 0) > 500:
        html = f'<textarea {attrs}>{e(value or "")}</textarea>'
    else:
        html = f'<input {attrs} value="{e(value if value is not None else "")}">'
    return f'<label>{text(field)}{html}</label>'


def form(name, values=None, *, fixed=(), primary=False):
    model, label, _ = COMMANDS[name]
    schema = model.model_json_schema()
    values = values or {}
    fields = "".join(f'<input type="hidden" name="{k}" value="{e(values[k])}">' if k in fixed
                     else control(k, v, k in schema.get("required", []), values)
                     for k, v in schema["properties"].items())
    return f"""<form method="post" class="office-form">
    <input type="hidden" name="action" value="memory">
    <input type="hidden" name="operation" value="{name}">
    {fields}<button class="button {"primary" if primary else "secondary"}">{tr(label)}</button></form>"""


def parse(model, data):
    args = {}
    for key, spec in model.model_json_schema()["properties"].items():
        value = data.get(key, "")
        if spec.get("type") == "array":
            args[key] = [v.strip() for v in value.split(",") if v.strip()]
        elif spec.get("type") == "boolean":
            args[key] = bool(value)
        elif value:
            args[key] = value
    return args


GROUPS = {
    "Materials": ("contexts", "create_context", "materials", "sync", "material", "versions", "search",
                  "semantic", "save_result", "correct_tags", "reprocess", "link", "graph"),
    "Sources": ("catalog", "request", "sources", "connect", "refresh", "configure_source", "catalog_entry"),
    "Access": ("capabilities", "manager", "inspect", "explain", "preview", "share", "delegate", "requests", "review",
               "audit", "policy", "team", "rule", "category"),
}


def url(project, **values):
    return "?" + e(urlencode(dict(project=project, view="memory", **values)))


def output(result, project):
    if isinstance(result, dict):
        return '<dl>' + "".join(f'<dt>{text(k)}</dt><dd>{output(v, project)}</dd>'
                                 for k, v in result.items()) + '</dl>'
    if isinstance(result, list):
        return "".join(f'<div>{output(v, project)}</div>' for v in result) or "—"
    if isinstance(result, bool):
        return tr("Yes") if result else tr("No")
    return e(result if result is not None else "—")


def item_link(project, row):
    project = row.get("project", project)
    key = row.get("resource", row.get("id"))
    state = text("conflict" if row.get("conflict") else row.get("state", "ready"))
    snippet = f'<p>{e(row["body"][:250])}</p>' if "body" in row else ""
    return f"""<article class="memory-row"><a href="{url(project, record=key)}">{e(row["title"])}</a>
        <small>{e(project)} · {state} · v{row["version"]}</small>{snippet}</article>"""


def section(label, content, opened=False):
    return f'<details {"open" if opened else ""}><summary>{tr(label)}</summary>{content}</details>'


def card(project, item, tag="section"):
    fields = dict(resource=item["id"], revision=item["revision"])
    share = ""
    if item["can_share"]:
        defaults = item | fields
        share = section("Set audience", form("preview", defaults, fixed=fields) +
                        form("share", defaults, fixed=fields))
    return f"""<{tag} class="panel office-card">
        <h2>{e(item["title"])}</h2><p>{text(item["visibility"])} · {e(item["owner"])}</p>
        <code>{item["id"]}</code>{share}</{tag}>"""


def board(store, project, params, enabled):
    context = params.get("context")
    if params.get("record"):
        key = params["record"]
        data = execute(store, "material", {"resource": key})
        actions = form("versions", {"resource": key}, fixed=("resource",))
        if data["can_write"] and data["owner"] == store.user:
            actions += form("reprocess", dict(resource=key, revision=data["revision"]), fixed=("resource", "revision"))
        return f"""<a href="{url(project, context=data["context"])}">← {tr("Back to context")}</a>
            <div class="office-grid"><section class="office-card panel">
            <p>{text(data["state"])} · v{data["version"]} · {e(data["actor"])}</p>
            <pre>{e(data["body"])}</pre><p>{e(", ".join(data["labels"]))}</p>
            {section("Details", output(data, project))}{actions}</section>{card(project, data)}</div>"""
    offset = int(params.get("offset", "0"))
    if context:
        item = execute(store, "inspect", dict(resource=context))
        sidebar = card(project, item, "div")
        if item["can_write"] and item["kind"] == "context":
            values = dict(context=context, version=1, external_id=token_hex(16))
            sidebar += section("New material", form("sync", values, fixed=values, primary=True))
    else:
        contexts = execute(store, "contexts", dict(limit=100))["items"]
        links = "".join(f"""<a class="memory-row" href="{url(project, context=r['id'])}">
            {e(r["title"])} <small>{text(r["visibility"])}</small></a>""" for r in contexts)
        sidebar = f'<h2>{tr("Work contexts")}</h2>{links}'
        if "memory_create_context" in enabled:
            sidebar += section("New private context", form("create_context", primary=True), not contexts)
    page_data = execute(store, "materials", dict(context=context, offset=offset))
    rows = "".join(item_link(project, row) for row in page_data["items"])
    if not rows:
        rows = f'<p class="muted">{tr("No visible materials yet")}</p>'
    if page_data["next"]:
        args = dict(offset=page_data["next"])
        if context:
            args["context"] = context
        rows += f'<a href="{url(project, **args)}">{tr("Next")}</a>'
    scope = f'<input type="hidden" name="context" value="{e(context)}">' if context else ""
    all_projects = ("" if context else f'<label class="memory-wide"><input type="checkbox" name="all_projects" '
                    f'value="1"> {tr("All accessible projects")}</label>')
    return f"""<div class="memory-board"><aside class="panel office-card">{sidebar}</aside>
        <section class="panel office-card"><h2>{tr("Recent materials")}</h2>
        <form method="post" class="memory-search">{scope}
        <input type="hidden" name="action" value="memory"><input type="hidden" name="operation" value="search">
        <input name="query" aria-label="{tr("Search memory")}" placeholder="{tr("Search memory")}">
        <button class="button secondary">{tr("Search")}</button>{all_projects}</form>{rows}</section></div>"""


def view(store, project, title, submitted, headers, projects, admin, params, organization):
    message = ""
    status = 200
    heading = tr("Work contexts")
    enabled = execute(store, "capabilities", {})["tools"]
    group = params.get("group", "Materials")
    if group not in GROUPS:
        group = "Materials"
    try:
        if submitted:
            name = submitted["operation"]
            model, _, write = COMMANDS[name]
            args = parse(model, submitted)
            multiple = name == "search" and submitted.get("all_projects")
            if multiple:
                result = OrganizationSearch.model_validate(args).run(organization, store.user)
            else:
                result = execute(store, name, args)
            if write and "visible_changes" not in result:
                destination = dict(project=project, view="memory", group=group, saved=1)
                if name == "create_context":
                    destination.update(context=result["id"])
                elif name in ("sync", "save_result"):
                    destination.update(record=result["resource"])
                elif name in ("share", "reprocess", "correct_tags"):
                    for key in ("record", "context"):
                        if params.get(key):
                            destination[key] = params[key]
                return RedirectResponse("?"+urlencode(destination), 303, headers=headers)
            if name in ("search", "semantic", "materials"):
                content = "".join(item_link(project, item) for item in result["items"]) or tr("No results")
                if result["next"]:
                    following = form(name, args | dict(offset=result["next"]))
                    if multiple:
                        following = following.replace("</form>", '<input type="hidden" name="all_projects" value="1"></form>')
                    content += following
            else:
                content = output(result, project)
                if name == "preview":
                    values = args | dict(policy_revision=result["policy_revision"])
                    content += form("share", values, fixed=("resource", "revision", "policy_revision"))
                elif "visible_changes" in result:
                    content += form(name, args | dict(preview=False), fixed=("revision",))
            message = f'<section class="panel office-card"><h2>{tr(COMMANDS[name][1])}</h2>{content}</section>'
        elif params.get("saved"):
            message = f'<p class="flash" data-flash>{tr("Saved")}</p>'
        if group == "Materials":
            content = board(store, project, params, enabled)
        elif group == "Sources":
            sources = execute(store, "sources", {})["items"]
            content = "".join(f"""<article class="memory-row"><a href="{url(project,context=r['id'])}">
                {e(r['title'])}</a><small>{text(r['status'])}</small><code>{r['id']}</code></article>"""
                              for r in sources)
        else:
            content = output(execute(store, "capabilities", {}), project)
    except (KeyError, ValueError, ValidationError, CoordinationError) as exc:
        status = 422
        error = str(exc) if isinstance(exc, CoordinationError) else "Check the fields"
        message = f'<p role="alert" class="flash failure">{e(tr(error))}</p>'
        content = ""
    tools = "".join(section(COMMANDS[name][1], form(name)) for name in GROUPS[group]
                    if "memory_"+name in enabled)
    nav = "".join(f"""<a href="{url(project,group=k)}" {"aria-current=page" if group==k else ""}>
                    {tr(k)}</a>""" for k in GROUPS)
    sidebar = menu(project, projects, store.user, "memory", (title, admin))
    return HTMLResponse(page(f"""<div class="shell">{sidebar}<main class="container memory">
        <div class="page-heading"><h1>{heading}</h1><nav class="tabs">{nav}</nav></div>
        {message}{content}<section class="panel office-card memory-options">
        {section("More actions", f'<div class="office-grid">{tools}</div>', group != "Materials")}
        </section></main></div>""", heading), status, headers=headers)
