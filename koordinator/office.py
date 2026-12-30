from html import escape
from time import time

from psycopg.errors import UniqueViolation
from starlette.responses import HTMLResponse, RedirectResponse

from koordinator import invite_views
from koordinator.i18n import tr
from koordinator.dashboard_views import empty, menu, page
from koordinator.store import CoordinationError


SECTIONS = {"runs": "Review", "documents": "Knowledge base", "findings": "Findings",
            "summary": "Team", "events": "Activity log"}
LABELS = {"process": "Workflow", "knowledge": "Knowledge", "rule": "Policy", "publish": "Publish",
          "submit": "Submit for review", "approve": "Approve", "return": "Send back",
          "start": "Start", "report": "Add finding", "correct": "Describe fix",
          "verify": "Verify fix", "transfer": "Transfer task"}


def e(value):
    return escape(str(value))


def form(action, subject=None, version=0, ref=0, prompt="Comment", label="Task", extra=""):
    prompt, label = tr(prompt), tr(label)
    field = (f'<label>{label}<input required name="subject" maxlength="160"></label>' if subject is None
             else f'<input type="hidden" name="subject" value="{e(subject)}">')
    text = f'<label>{prompt}<textarea required maxlength="8000" name="text"></textarea></label>' if prompt else ""
    return f"""<form method="post" class="office-form" data-edit>
    <input type="hidden" name="action" value="office"><input type="hidden" name="operation" value="{action}">
    <input type="hidden" name="version" value="{version}"><input type="hidden" name="ref" value="{ref}">
    {field}{extra}{text}<button class="button secondary">{tr(LABELS[action])}</button></form>"""


def office(store, project, title, submitted, params, headers, projects, admin):
    section = params.get("section", "runs")
    if section not in SECTIONS:
        section = "runs"
    base = f"?project={project}&amp;view=office&amp;section="
    error = ""
    if submitted:
        try:
            result = store.apply(submitted["operation"], submitted["subject"], submitted.get("text", ""),
                        int(submitted["version"]), int(submitted.get("previous") or submitted["ref"]),
                        publish=submitted.get("publish") == "yes")
            if submitted.get("inbox") and submitted["operation"] in ("approve", "return"):
                return RedirectResponse(f"?project={project}&view=inbox", 303, headers=headers)
            destination = base.replace("&amp;", "&") + section
            if section == "documents":
                if result["action"] in ("process", "knowledge", "rule"):
                    destination += f'&doc={result["result"]}'
                elif result["action"] == "publish":
                    destination += f'&doc={int(submitted["subject"])}'
            return RedirectResponse(destination, 303, headers=headers)
        except (ValueError, KeyError, CoordinationError) as exc:
            error = e(exc) if isinstance(exc, CoordinationError) else tr('Check the fields')
    data = store.overview()
    lead = "manage" in data["permissions"]
    write = "write" in data["permissions"]
    cards = []

    def card(heading, body, anchor=""):
        target = f' id="{anchor}"' if anchor else ""
        cards.append(f'<section class="panel office-card"{target}><h2>{heading}</h2>{body}</section>')

    docs = data["documents"]
    if section == "documents":
        from koordinator.library_view import library
        cards.append(library(project, docs, params, lead, write, submitted, error, store.user))
    elif section == "runs":
        if lead:
            seen = set()
            for d in docs:
                if d["kind"] == "process" and d["approved_by"] and d["title"] not in seen:
                    seen.add(d["title"])
                    card(f'{e(d["title"])} · v{d["version"]}', form("start", ref=d["id"], prompt=""))
        starts, cards = cards, []
        for r in sorted(data["runs"], key=lambda r: not r["waiting"]):
            stages = r["body"].splitlines()
            done = r["step"] == len(stages)
            stage = tr('All steps approved') if done else f'{tr('Step')} {r["step"] + 1} {tr('of')} {len(stages)}'
            task = e(r["task_id"])
            body = f'<a href="?project={project}&amp;task={task}">{task}</a> · {e(r["owner"])}<h3>{stage}</h3>'
            progress = "".join(
                f'<li class="{"passed" if i < r["step"] else "current" if i == r["step"] else ""}">{e(label)}</li>'
                for i, label in enumerate(stages)
            )
            body += f'<ol class="steps">{progress}</ol>'
            if r["evidence"]:
                label = tr('Result') if r["waiting"] else tr('Reviewer comment')
                body += f'<strong>{label}</strong><pre>{e(r["evidence"])}</pre>'
            if r["waiting"]:
                body += f"<p>{tr('In review')}</p>"
                if lead:
                    if r["owner"] != store.user:
                        body += form("approve", task, r["revision"])
                    body += (f'<details><summary>{tr('Request changes')}</summary>' +
                             form("return", task, r["revision"], prompt=tr('What needs to change?')) + "</details>")
            elif not done and write and r["owner"] == store.user:
                body += form("submit", task, r["revision"], prompt=tr('Result and evidence'))
            card(f'{e(r["title"])} · v{r["version"]}', body, "run-" + task)
        if starts:
            cards.append(f'<details class="panel office-card"><summary>{tr('Start workflow')}</summary>' +
                         "".join(starts) + "</details>")
    elif section == "findings":
        tasks = store.snapshot(store.user)["tasks"]
        owners = {t["id"]: t["owner"] for t in tasks}
        if write and tasks:
            options = "".join(f'<option value="{e(t["id"])}">{e(t["id"])} · {e(t["summary"])}</option>' for t in tasks)
            previous = "".join(f'<option value="{f["id"]}">{e(f["issue"][:100])}</option>' for f in data["findings"])
            cards.append(f"""<details class="action sheet"><summary>+ {tr('Report issue')}</summary>
              <form class="office-form" method="post" data-edit>
              <input type="hidden" name="action" value="office"><input type="hidden" name="operation" value="report">
              <input type="hidden" name="version" value="0"><input type="hidden" name="ref" value="0">
              <label>{tr('Affected task')}<select data-search="{tr('Search tasks')}" name="subject" required>
              <option value="">{tr('Select task')}</option>{options}</select></label>
              <label>{tr('Related issue (optional)')}<select data-search="{tr('Search issues')}" name="previous">
              <option value="">{tr('None')}</option>{previous}</select></label>
              <label>{tr('What needs fixing?')}<textarea name="text" required maxlength="8000"></textarea></label>
              <button class="button primary">{tr('Report issue')}</button></form></details>""")
        if not data["findings"]:
            cards.append(empty(tr("No open issues"), tr("Select an existing task to report a problem."), "findings"))
        for f in data["findings"]:
            body = f'<p>{e(f["author"])} · {e(f["issue"])}</p><pre>{e(f["correction"] or "")}</pre>'
            if f["previous"]:
                body += f'<p>{tr('Repeat of')} №{f["previous"]}</p>'
            if f["verified_by"]:
                body += f'<p>{tr('Verified by')} {e(f["verified_by"])}</p>'
            elif write:
                if owners.get(f["task_id"]) == store.user:
                    body += form("correct", f["id"], prompt=tr('Root cause and fix from the task owner'))
                if lead and f["correction"] and owners.get(f["task_id"]) != store.user:
                    body += form("verify", f["id"])
            if write:
                body += (f'<details><summary>{tr('Propose a policy')}</summary>' +
                         form("rule", ref=f["id"], label=tr('New policy'), prompt=tr('Policy text')) + "</details>")
            card(f'№{f["id"]} · {e(f["task_id"])}', body, f'finding-{f["id"]}')
    elif section == "summary":
        tasks = store.snapshot(store.user)["tasks"]
        members = data["members"] if lead else [{"login": name, "role": "", "active": True}
                                                for name in sorted({r["owner"] for r in data["summary"]} | {store.user})]
        rows = []
        for m in members:
            login = m["login"]
            owned = [t for t in tasks if t["owner"] == login]
            links = "".join(f'<a href="?project={project}&amp;task={e(t["id"])}">{e(t["summary"])}</a>' for t in owned)
            agents = ", ".join(e(a["login"]) for a in members if a.get("sponsor")==login and a["active"])
            rows.append(f"""<div class="member-row" data-match data-role="{e(m['role'])}" data-active="{int(m['active'])}"><strong>{e(login)}</strong>
                <span>{e(tr(m['role']))} {'' if m['active'] else tr('Disabled')}</span>
                <div>{links or '—'}</div><small>{agents or e(m.get('sponsor') or '—')}</small></div>""")
        cards.append(f"""<section class="roster"><input data-filter type="search" placeholder="{tr('Search teammates')}">
          <div class="member-row"><small>{tr('Team')}</small><small>{tr('Role')}</small>
          <small>{tr('Tasks')}</small><small>{tr('AI client')}</small></div>{"".join(rows)}</section>""")
        if lead and tasks:
            options = "".join(f'<option value="{e(m["login"])}">{e(m["login"])}</option>' for m in members if m["active"] and m["role"] in ("worker", "lead"))
            cards.append(f'<details class="office-card panel"><summary>{tr("Transfer task")}</summary>')
            for t in tasks:
                picker = f'<label>{e(t["summary"])}<select name="text" data-search="{tr("Search teammates")}">{options}</select></label>'
                cards.append(form("transfer", t["id"], t["revision"], prompt="", extra=picker))
            cards.append('</details>')
    else:
        cards.append(f'<input type="search" data-filter placeholder="{tr("Search activity")}">')
        for ev in data["events"]:
            note = e(ev["note"] or "")
            cards.append(f"""<article class="event-row" data-match><strong>{e(ev["actor"])}</strong>
              <span>{e(tr(LABELS.get(ev["action"], ev["action"])))} · {e(ev["subject"])}</span>
              <small>{e(ev["at"])} · {e(ev["sponsor"] or "")}</small>
              {f'<details><summary>{tr("Details")}</summary><pre>{note}</pre></details>' if note else ""}</article>""")
    content = "".join(cards) or empty(tr('No entries yet. Create workflows in the knowledge base.'), symbol=section)
    sidebar = menu(project, projects, store.user, section, (title, admin))
    return HTMLResponse(page(f"""<main class="container"><div class="page-heading"><h1>{tr(SECTIONS[section])}</h1></div>
        {f'<p class="flash failure">{error}</p>' if error else ''}
        <div class="desk desk-{section}">{content}</div></main>""", tr(SECTIONS[section]), navigation=sidebar),
        status_code=422 if error else 200, headers=headers)


async def manage(request, directory, org, actor, headers, session):
    people = directory.people(org.key)
    error = ""
    if request.method == "POST":
        async with request.form(max_fields=7, max_files=0) as fields:
            if "invite_action" in fields:
                try:
                    return await invite_views.handle(request, org, actor, fields, session, headers)
                except CoordinationError:
                    error = tr("Insufficient permissions")
                except UniqueViolation:
                    error = tr("Username taken or request already pending.")
                except ValueError as exc:
                    error = tr(str(exc))
            else:
                project = fields.get("project")
                login = fields.get("login")
                role = fields.get("role")
                if role in ("offboard", "admin", "member") and login in people and actor != login:
                    try:
                        if role == "offboard":
                            directory.offboard(org.key, actor, login)
                        else:
                            directory.administrator(org.key, login, role == "admin", actor=actor)
                        return RedirectResponse("team?members=1", 303, headers=headers)
                    except CoordinationError:
                        error = tr("Cannot change permissions")
                elif role == "create":
                    try:
                        directory.project(org.key, project, creator=actor)
                        return RedirectResponse(f"./?project={project}", 303, headers=headers)
                    except (CoordinationError, ValueError, UniqueViolation):
                        error = tr('Check the project name')
                elif (project not in org.entries or login not in people or actor == login
                      or role not in ("viewer", "worker", "lead", "off")):
                    error = tr('Cannot change permissions')
                else:
                    try:
                        directory.change_project_access(org.key, actor, project, login, role)
                    except CoordinationError:
                        error = tr("Cannot change permissions")
        if not error:
            return RedirectResponse("team", 303, headers=headers)
    create_form = f"""<form method="post" class="office-form"><input type="hidden" name="role" value="create">
        <label>{tr('New project')}<input required name="project" pattern="[a-z][a-z0-9\\-]{{0,62}}"></label>
        <button class="button primary">{tr('Create')}</button></form>"""
    if request.query_params.get("new") == "project":
        return HTMLResponse(page(f"""<main class="container project-config">
            <h1>{tr('New project')} · {e(org.title)}</h1>
            <section class="panel office-card">
            <p>{tr('Use lowercase letters, numbers and hyphens. Start with a letter.')}</p>
            <p role="alert">{e(error)}</p>{create_form}
            <a href="./">{tr('Cancel')}</a></section></main>""", tr('New project')), 422 if error else 200, headers=headers)
    sections = []
    with directory.path.connection() as db:
        admins = {r[0] for r in db.execute("SELECT login FROM administrator WHERE org=?", (org.key,))}
        outstanding = {r[0] for r in db.execute(
            "SELECT DISTINCT issuer FROM invitation WHERE org=? AND active", (org.key,))}
    active = set(admins)
    for project, store in sorted(org.entries.items()):
        with store.connection() as db:
            outstanding.update(r[0] for r in db.execute(
                "SELECT DISTINCT sponsor FROM access WHERE role='agent' AND enabled=1"))
            roles = {row["login"]: row["role"] for row in db.execute(
                "SELECT login,role FROM access WHERE enabled=1 AND (expires IS NULL OR expires>?)", (time(),))}
        active.update(roles)
        own_role = {"viewer": tr("Viewer"), "worker": tr("Assignee"), "lead": tr("Lead"),
                    "legacy": tr("Legacy permissions")}.get(roles.get(actor), tr("No access"))
        forms = [f'<p class="muted">{e(actor)} · {own_role}</p>']
        for login in people:
            if login == actor:
                continue
            current = roles.get(login, "off")
            options = "".join(f'<option value="{value}" {"selected" if value == current else ""}>{name}</option>'
                              for value, name in (("off", tr('No access')), ("viewer", tr('Viewer')),
                                                  ("worker", tr('Assignee')), ("lead", tr('Lead')),
                                                  ("legacy", tr('Legacy permissions'))))
            forms.append(f"""<form method="post" class="office-form">
              <input type="hidden" name="project" value="{e(project)}"><input type="hidden" name="login" value="{e(login)}">
              <label>{e(login)}<select name="role">{options}</select></label>
              <button class="button secondary">{tr('Save')}</button></form>""")
        sections.append(f'<section class="panel office-card"><h2>{e(project)}</h2>{"".join(forms)}</section>')
    roster = []
    for login in people:
        if login == actor:
            continue
        admin = login in admins
        status = tr("Administrator") if admin else tr("Member") if login in active else tr("No access")
        offboard = (f'<button class="button secondary" name="role" value="offboard">{tr("Revoke all access")}</button>'
                    if login in active or login in outstanding else "")
        roster.append(f"""<form method="post" class="admin-row">
            <input type="hidden" name="login" value="{e(login)}">
            <span><strong>{e(login)}</strong><small>{status}</small></span>
            <button class="button secondary" name="role" value="{'member' if admin else 'admin'}">
            {tr('Remove admin role') if admin else tr('Make admin')}</button>{offboard}</form>""")
    return HTMLResponse(page(f"""<main class="container"><a href="/">{tr('Organizations')}</a> <a href="./">{tr('Back to tasks')}</a>
        <h1>{e(org.title)} · {tr('Organization settings')}</h1><p role="alert">{e(error)}</p>
        <section class="access-area">{invite_views.panel(directory, org, session)}</section>
        <section class="access-area">{invite_views.delegation_panel(org, actor)}</section>
        <section class="panel office-card org-people"><h2>{tr('Organization members')}</h2>
        <p class="muted">{tr("Revoking access disables every project, AI grant and invitation issued by this person in this organization. Server roles and other organizations are unaffected.")}</p>
        {"".join(roster) or tr("No other members.")}</section>
        {create_form}<div class="office-grid">{"".join(sections)}</div>
        </main>""", tr('Access permissions')), 422 if error else 200, headers=headers)


async def project_settings(request, directory, org, actor, headers):
    from koordinator.workspace import require, rights

    project = request.query_params.get("project")
    require(project in org.entries)
    store = org.entries[project]
    change = request.method == "POST"
    if change:
        async with request.form(max_fields=2, max_files=0) as fields:
            target, role = fields.get("login"), fields.get("role")
    people = set(directory.people(org.key))
    roles = {"viewer": tr("Viewer"), "worker": tr("Assignee"), "lead": tr("Lead")}
    with store.connection(write=change) as db:
        require("manage" in rights(db, actor))
        members = {row["login"]: row for row in db.execute(
            "SELECT login,role,expires FROM access WHERE enabled=1 AND role!='agent' "
            "AND (expires IS NULL OR expires>?) ORDER BY login", (time(),))
            if row["login"] in people}
        if change:
            require(target in members and target != actor and role in roles)
            store.set_access(db, actor, target, role, expires=members[target]["expires"])
            return RedirectResponse(f"settings?project={project}", 303, headers=headers)
    forms = []
    for login, row in members.items():
        if login == actor:
            forms.append(f'<p>{e(login)} · {tr("Lead")}</p>')
            continue
        options = "".join(f'<option value="{value}" {"selected" if value == row["role"] else ""}>{name}</option>'
                          for value, name in roles.items())
        if row["role"] == "legacy":
            options += f'<option disabled selected>{tr("Legacy permissions")}</option>'
        forms.append(f"""<form method="post" class="office-form">
            <input type="hidden" name="login" value="{e(login)}">
            <label>{e(login)}<select name="role">{options}</select></label>
            <button class="button secondary">{tr("Save")}</button></form>""")
    return HTMLResponse(page(f"""<main class="container project-config">
        <h1>{tr('Project settings')} · {e(project)}</h1>
        <p class="muted">{tr("Role changes apply only to this project.")}</p>
        <section class="panel office-card"><h2>{tr('Team')}</h2>{"".join(forms)}</section>
        </main>""", tr("Project settings")), headers=headers)
