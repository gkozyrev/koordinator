"""Project document browser. Private context records stay in the memory interface."""
from html import escape as e

from koordinator.dashboard_views import MARKDOWN, hidden, link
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
        return tools + f'<section class="panel office-card">{tr("No documents yet")}</section>'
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


def search_page(store, project, projects, org, query):
    """Search only the active project, using the same authorization as each reader."""
    from koordinator.dashboard_views import menu, page
    from koordinator.memory.commands import execute

    results = []
    query = query[:160].strip()
    if query:
        def match(label, title, body="", **target):
            if query.casefold() in (title+" "+body).casefold():
                results.append(f'<a href="{link(project, **target)}"><small>{tr(label)}</small><strong>{e(title)}</strong></a>')

        snapshot = store.snapshot(store.user)
        for task in snapshot["tasks"]:
            match("Tasks", task["id"]+" · "+task["summary"], task=task["id"])
        for row in snapshot["questions"] + store.decisions():
            match("Decisions" if row["decision"] else "Questions", row["message"],
                  row["decision"] or row["reply"] or "", question=row["id"])
        data = store.overview()
        for row in data["documents"]:
            match("Knowledge base", row["title"], row["body"], view="office", section="documents", doc=row["id"])
        for row in data["findings"]:
            match("Findings", row["issue"], view="office", section="findings")
        if "files" in store.permissions():
            from koordinator.drive import catalog
            files, _, _ = catalog(store, query)
            seen = set()
            for file in files:
                group = (file["origin"], file["path"])
                if group in seen:
                    continue
                seen.add(group)
                results.append(f'<a href="{link(project, view="drive", q=query)}"><small>{tr("Drive")} · '
                               f'{e(file["source"])}</small><strong>{e(file["path"])}</strong></a>')
        for row in execute(store, "search", {"query": query})["items"]:
            results.append(f'<a href="{link(project, view="memory", record=row["resource"])}"><small>{tr("Work contexts")}</small>'
                           f'<strong>{e(row["title"])}</strong>{e(row["body"][:180])}</a>')
    sidebar = menu(project, projects, store.user, "search", org)
    return page(f"""<main class="container main-search">
        <h1>{tr("Search project")} · {e(project)}</h1>
        <form class="office-form" method="post">{hidden("action","search")}
        <input type="search" name="query" aria-label="{tr('Search project')}" autofocus required maxlength="160" value="{e(query)}">
        <button class="button primary">{tr("Search")}</button></form>
        <section class="catalog">{"".join(results) or (tr('No matches') if query else '')}</section></main>""", tr("Search project"), navigation=sidebar)
