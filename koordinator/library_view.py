"""Project document browser. Private context records stay in the memory interface."""
from html import escape as e

from koordinator.dashboard_views import MARKDOWN, empty, hidden, link
from koordinator.i18n import tr


def library(project, docs, params, lead, write, submitted, error, user):
    kinds = {"knowledge": tr("Guide"), "process": tr("Workflow"), "rule": tr("Policy")}
    available = [k for k in kinds if lead or k != "process"]

    def url(**fields):
        return link(project, view="office", section="documents", **fields)

    def label(doc):
        return tr("Published") if doc["approved_by"] else tr("Draft")

    selected = next((d for d in docs if str(d["id"]) == params.get("doc")), docs[0] if docs else None)
    mode = params.get("editor")
    edit = selected if mode == "edit" else None
    if write and mode in ("new", "edit") and (not edit or edit["kind"] in available):
        fields = submitted or {}
        title = edit["title"] if edit else fields.get("subject", "")
        content = fields.get("text", edit["body"] if edit else "")
        kind = edit["kind"] if edit else fields.get("operation", "knowledge")
        choices = "".join(f'<label><input type="radio" name="operation" value="{k}" {"checked" if kind == k else ""}>{kinds[k]}</label>'
                          for k in available if not edit or k == kind)
        marks = [("Heading2", "## ", "Heading"), ("Bold", "**", "Bold"), ("Italic", "*", "Italic"),
                 ("List", "- ", "List"), ("ListOrdered", "1. ", "Numbered list"),
                 ("ListChecks", "- [ ] ", "Checklist"), ("Quote", "> ", "Quote")]
        toolbar = "".join(f'<button type="button" data-mark="{mark}" data-glyph="{glyph}" '
                          f'aria-label="{tr(label)}" title="{tr(label)}">{tr(label)}</button>'
                          for glyph, mark, label in marks)
        publish = (f'<button class="button primary" name="publish" value="yes" data-symbol="Check">'
                   f'{tr("Publish")}</button>') if lead else ""
        return f"""<form method="post" class="writer" data-edit>
            {hidden('action', 'office')}{hidden('version', edit['version'] if edit else 0)}{hidden('ref', 0)}
            <div class="page-heading"><a href="{url()}">← {tr('Knowledge base')}</a>
            <span class="ws-status hue3">{tr("Draft")}</span>
            <button class="button {"secondary" if lead else "primary"}" data-symbol="Save">{tr('Save draft')}</button>
            {publish}</div>
            <div class="doc-page"><div class="ribbon"></div><div class="writing"><div class="types">{choices}</div>
            <input name="subject" required aria-label="{tr('Title')}" placeholder="{tr('Untitled document')}" value="{e(title)}" maxlength="160" {'readonly' if edit else ''}>
            <div class="doc-meta">{e(user)} · {e(project)}</div>
            <p class="steps-help">{tr('One step per line')}</p>
            <div class="format-tools">{toolbar}</div>
            <textarea name="text" required maxlength="8000" aria-label="{tr('Content')}" placeholder="{tr('Content')}">{e(content)}</textarea>
            <p class="muted">{tr("Project documents are visible to project members. Use Work contexts for private materials.")}</p>
            </div></div></form>"""

    new = f'<a class="button primary" href="{url(editor="new")}">+ {tr("New document")}</a>' if write else ""
    tools = f"""<div class="page-heading"><p class="muted">{tr('Project documents are visible to project members. Use Work contexts for private materials.')}</p>{new}</div>"""
    if not docs:
        return tools + empty(tr("No documents yet"), symbol="documents")
    entries = "".join(f"""<a href="{url(doc=d['id'])}" data-match data-kind="{d['kind']}" data-draft="{int(not d['approved_by'])}" {'aria-current="page"' if d==selected else ''}>
        <strong>{e(d['title'])}</strong><small>{kinds[d['kind']]} · v{d['version']} · {label(d)}</small></a>""" for d in docs)
    d = selected
    actions = ""
    if write and d["kind"] in available and not any(
            x["title"] == d["title"] and x["kind"] == d["kind"] and x["version"] > d["version"] for x in docs):
        actions += f'<a class="button secondary" href="{url(editor="edit",doc=d["id"])}">{tr("Propose a new version")}</a>'
    if lead and not d["approved_by"]:
        actions += f"""<form method="post">{hidden("action","office")}{hidden("operation","publish")}
            {hidden("subject",d["id"])}{hidden("version",0)}{hidden("ref",0)}
            <button class="button primary">{tr("Publish")}</button></form>"""
    content = MARKDOWN.render(d["body"]) if d["kind"] != "process" else '<ol>'+''.join(
        f'<li>{e(s)}</li>' for s in d["body"].splitlines())+'</ol>'
    return tools + f"""<div class="library"><section class="catalog"><input type="search" data-filter placeholder="{tr('Search documents')}">
        {entries}</section><article class="writer"><div class="ribbon"></div><div class="writing">
        <div class="page-heading"><small>{kinds[d['kind']]} · {label(d)}</small>{actions}</div>
        <h2>{e(d['title'])}</h2><p class="muted">{e(d['author'])} · v{d['version']} · {e(d['approved_by'] or tr('Draft'))}</p>
        {f'<p>{tr("Based on finding")} №{d["finding"]}</p>' if d["finding"] else ""}
        <div class="reading">{content}</div></div></article></div>"""


def search_page(store, project, projects, org, form):
    from koordinator import ai_gateway
    from koordinator.dashboard_views import menu, page
    from koordinator.project_search import SOURCES, search
    from koordinator.store import CoordinationError

    query = form.get("query", "")
    query = query[:160].replace("\0", "").strip() if isinstance(query, str) else ""
    sources = {"": "All sources", **SOURCES}
    if "files" not in store.permissions():
        sources.pop("file")
    source = form.get("source", "")
    if not isinstance(source, str) or source not in sources:
        source = ""
    options = "".join(f'<option value="{key}" {"selected" if key == source else ""}>{tr(label)}</option>'
                      for key, label in sources.items())
    raw = str(form.get("offset", ""))
    offset = int(raw) if raw.isdecimal() and len(raw) <= 9 else 0
    smart = form.get("smart") == "1"
    try:
        with store.connection() as db:
            profile = ai_gateway.resolve(db, "search")
        model = e(profile["model"])
        control = f"""<label class="query-ai"><input name="smart" type="checkbox" value="1" {"checked" if smart else ""}>
            {tr('Expand with AI')} · {model} <small>{tr('Only your query is sent to the model.')}</small></label>"""
    except (CoordinationError, ValueError, TypeError):
        control = ""

    results = []
    notice = ""
    navigation = ""
    if query:
        reuse = None
        if raw and form.get("original") == query and form.get("original_source") == source:
            reuse = [form.get(f"alternative{i}") for i in range(4)]
        else:
            offset = 0
        response = search(store, query, source=source, smart=smart, offset=offset, reuse=reuse)
        navigation = hidden("original", query) + hidden("original_source", source)
        navigation += "".join(hidden(f"alternative{i}", term) for i, term in enumerate(response["alternatives"]))
        if response["fallback"]:
            notice = tr("AI expansion unavailable. Showing local matches.")
        elif response["alternatives"]:
            notice = tr("Also searched for") + " · " + e(" · ".join(response["alternatives"]))
        for hit in response["items"]:
            key, kind = hit["key"], hit["kind"]
            target = {
                "task": dict(task=key), "question": dict(question=key), "decision": dict(question=key),
                "document": dict(view="office", section="documents", doc=key),
                "finding": dict(view="office", section="findings"),
                "file": dict(view="drive", focus=key), "memory": dict(view="memory", record=key),
            }[kind]
            href = link(project, **target)
            if kind == "finding":
                href += "#finding-" + key
            label = tr(SOURCES[kind])
            if kind in ("file", "document", "memory"):
                label += f' · v{hit["version"]}'
            if hit["related"]:
                label += " · " + tr("Related")
            results.append(f"""<a href="{href}"><small>{label}</small>
                <strong>{e(hit["title"])}</strong><span>{e(hit["excerpt"])}</span></a>""")
        if not results:
            results.append(empty(tr("No matches"), tr("Try changing the search or filters."), "search"))
        for pos, label in ((offset-25, "Previous"), (response["next"], "Next")):
            if pos is not None and pos >= 0:
                navigation += f'<button type="submit" class="button secondary" name="offset" value="{pos}">{tr(label)}</button>'
    sidebar = menu(project, projects, store.user, "search", org)
    return page(f"""<main class="container main-search">
        <h1>{tr("Search project")} · {e(project)}</h1>
        <p class="muted">{tr("Search by title, content or tag. Results follow your access permissions.")}</p>
        <form method="post">{hidden("action","search")}
        <div class="query-bar"><input type="search" name="query" aria-label="{tr('Search project')}" autofocus required maxlength="160" value="{e(query)}">
        <select name="source" aria-label="{tr('All sources')}">{options}</select>
        <button class="button primary">{tr("Search")}</button></div>{control}
        <p class="muted" role="status">{notice}</p>
        <section class="query-results">{"".join(results)}</section>
        <div class="form-actions">{navigation}</div></form></main>""", tr("Search project"), navigation=sidebar)
