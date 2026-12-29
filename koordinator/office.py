from html import escape

from psycopg.errors import UniqueViolation
from starlette.responses import HTMLResponse, RedirectResponse

from koordinator import invite_views
from koordinator.i18n import tr
from koordinator.dashboard_views import menu, page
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
            store.apply(submitted["operation"], submitted["subject"], submitted.get("text", ""),
                        int(submitted["version"]), int(submitted.get("previous") or submitted["ref"]))
            if submitted.get("inbox") and submitted["operation"] in ("approve", "return"):
                return RedirectResponse(f"?project={project}&view=inbox", 303, headers=headers)
            return RedirectResponse(base.replace("&amp;", "&") + section, 303, headers=headers)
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
        if write:
            for kind in (["process"] if lead else []) + ["rule", "knowledge"]:
                card(f"{tr('New document')} · " + tr(LABELS[kind]), form(kind, label=tr('Title'),
                     prompt=tr('One step per line') if kind == "process" else tr('Content')))
        seen = set()
        for d in docs:
            key = d["kind"], d["title"]
            body = f'<p>{e(d["author"])} · {e(d["approved_by"] or tr('Draft'))}</p><pre>{e(d["body"])}</pre>'
            if d["finding"]:
                body += f'<p>{tr('Based on finding')} №{d["finding"]}</p>'
            if lead and not d["approved_by"]:
                body += form("publish", d["id"], prompt="")
            if key not in seen and write and (lead or d["kind"] != "process"):
                body += f'<details><summary>{tr('Propose a new version')}</summary>' + form(*key, d["version"]) + "</details>"
            seen.add(key)
            card(f'{tr(LABELS[d["kind"]])} · {e(d["title"])} · v{d["version"]}', body)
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
        if write:
            card(tr('New finding'), form("report", prompt=tr('What needs fixing?'),
                 extra=f'<label>{tr('Previous finding number (optional)')}<input type="number" min="1" name="previous"></label>'))
        for f in data["findings"]:
            body = f'<p>{e(f["author"])} · {e(f["issue"])}</p><pre>{e(f["correction"] or "")}</pre>'
            if f["previous"]:
                body += f'<p>{tr('Repeat of')} №{f["previous"]}</p>'
            if f["verified_by"]:
                body += f'<p>{tr('Verified by')} {e(f["verified_by"])}</p>'
            elif write:
                body += form("correct", f["id"], prompt=tr('Root cause and fix from the task owner'))
                if lead and f["correction"]:
                    body += form("verify", f["id"])
            if write:
                body += (f'<details><summary>{tr('Propose a policy')}</summary>' +
                         form("rule", ref=f["id"], label=tr('New policy'), prompt=tr('Policy text')) + "</details>")
            card(f'№{f["id"]} · {e(f["task_id"])}', body)
    elif section == "summary":
        for m in data["members"]:
            card(e(m["login"]), f'<p>{e(m["role"])} · {e(m["sponsor"] or "—")} · '
                 f'{tr('Enabled') if m["active"] else tr('Disabled')}</p>')
        for row in data["summary"]:
            card(e(row["owner"]), f'{e(row["status"])} · {row["total"]}')
        if lead:
            for task in store.snapshot(store.user)["tasks"]:
                card(e(task["id"]), form("transfer", task["id"], task["revision"], prompt=tr('New owner username')))
    else:
        for ev in data["events"]:
            card(f'{e(ev["actor"])} · {e(tr(LABELS.get(ev["action"], ev["action"])))} · {e(ev["subject"])}',
                 f'<p>{e(ev["at"])} · {e(ev["sponsor"] or "")}</p><pre>{e(ev["note"])}</pre>')
    content = "".join(cards) or f'<p>{tr('No entries yet. Create workflows in the knowledge base.')}</p>'
    sidebar = menu(project, projects, store.user, section, (title, admin))
    return HTMLResponse(page(f"""<div class="shell">{sidebar}
        <main class="container"><div class="page-heading"><h1>{tr(SECTIONS[section])}</h1></div>
        {f'<p class="flash failure">{error}</p>' if error else ''}
        <div class="office-grid">{content}</div></main></div>""", tr(SECTIONS[section])),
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
                if role == "create":
                    try:
                        directory.project(org.key, project)
                    except (CoordinationError, ValueError):
                        error = tr('Check the project name')
                elif (project not in org.entries or login not in people or actor == login
                      or role not in ("viewer", "worker", "lead", "off")):
                    error = tr('Cannot change permissions')
                else:
                    store = org.entries[project]
                    store.grant(actor, login, role if role != "off" else "viewer", enabled=role != "off")
        if not error:
            return RedirectResponse("team", 303, headers=headers)
    sections = []
    for project, store in sorted(org.entries.items()):
        with store.connection() as db:
            roles = {row["login"]: row["role"] for row in db.execute("SELECT * FROM access WHERE enabled=1")}
        forms = []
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
    return HTMLResponse(page(f"""<main class="container"><a href="/">{tr('Organizations')}</a> · <a href="./">{tr('Back to tasks')}</a>
        <h1>{e(org.title)} · {tr('Access')}</h1><p role="alert">{e(error)}</p>
        {invite_views.panel(directory, org, session)}
        {invite_views.delegation_panel(org, actor)}
        <form method="post" class="office-form"><input type="hidden" name="role" value="create">
        <label>{tr('New project')}<input required name="project" pattern="[a-z][a-z0-9\\-]{{0,62}}"></label>
        <button class="button primary">{tr('Create')}</button></form><div class="office-grid">{"".join(sections)}</div>
        </main>""", tr('Access permissions')), 422 if error else 200, headers=headers)
