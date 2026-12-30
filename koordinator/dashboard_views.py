import re
from datetime import datetime
from html import escape
from urllib.parse import urlencode

from markdown_it import MarkdownIt
from markdown_it.renderer import RendererHTML

from koordinator.i18n import language, language_picker, tr


STATUS = {"active": "In progress", "blocked": "Blocker", "done": "Done"}
VIEWS = {"inbox": "Inbox", "tasks": "Tasks", "overlaps": "Overlaps", "questions": "Questions", "decisions": "Decisions", "archive": "Archive"}
LABELS = {"default": "Default"}


class DocumentRenderer(RendererHTML):
    def image(self, tokens, idx, options, env):
        token = tokens[idx]
        src = token.attrGet("src") or ""
        if not re.fullmatch(r"\?project=[a-z][a-z0-9-]*&view=drive&file=[0-9a-f]{32}&preview=1", src):
            return escape(token.content)
        return f'<img loading="lazy" src="{escape(src)}" alt="{escape(token.content)}">'

    def table_open(self, tokens, idx, options, env):
        return ('<div class="markdown-table" tabindex="0" role="region" aria-label="Table">'
                + self.renderToken(tokens, idx, options, env))

    def table_close(self, tokens, idx, options, env):
        return self.renderToken(tokens, idx, options, env) + "</div>\n"

    def renderToken(self, tokens, idx, options, env):
        token = tokens[idx]
        if token.type in {"th_open", "td_open"}:
            style = token.attrs.pop("style", "")
            alignment = style.removeprefix("text-align:")
            if alignment in {"left", "center", "right"}:
                token.attrSet("class", f"align-{alignment}")
        return super().renderToken(tokens, idx, options, env)


MARKDOWN = MarkdownIt("commonmark", {"html": False}, renderer_cls=DocumentRenderer)
MARKDOWN.enable(["table", "strikethrough"])


def workspace_shell(navigation, content):
    return f'<div class="shell ws">{navigation}{content}</div>'


def auth_page(title, content):
    """Render a public form or status with the same brand and language controls."""
    return page(f"""<main class="login">
        <img class="login-logo" src="/assets/logo-light.svg" alt="Koordinator" width="172">
        <section class="login-card"><h1>{escape(title)}</h1>{content}</section>
        </main>""", title, "login-page")


def page(body, title="Koordinator", body_class="", *, navigation=""):
    if navigation:
        body = workspace_shell(navigation, body)
    return f"""<!doctype html>
<html lang="{language.get()}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#1d1917">
<title>{escape(title)} · Koordinator</title>
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/assets/app.css">
<link rel="stylesheet" href="/assets/workspace.css">
<script src="/assets/app.js" defer></script>
<script src="/assets/workspace.js" defer></script>
</head>
<body class="{body_class}">{language_picker() if body_class == 'login-page' else ''}{body}</body>
</html>"""


def link(project, **params):
    query = {"project": project, **{k: v for k, v in params.items() if v}}
    return "/?" + escape(urlencode(query))


def person(user):
    return escape(user)


def initials(user):
    return person(user)[:1].upper()


def time_label(value):
    parsed = datetime.fromisoformat(value)
    machine = escape(value)
    return f'<time datetime="{machine}" title="{machine}">{parsed.strftime("%d.%m" if language.get() == "ru" else "%Y-%m-%d")}<span class="time-of-day">{parsed:%H:%M} UTC</span></time>'


def hidden(name, value):
    return f'<input type="hidden" name="{name}" value="{escape(str(value), quote=True)}">'


def pill(status):
    return f'<span class="pill {status}"><i></i>{tr(STATUS[status])}</span>'


def empty(title, description="", symbol="questions"):
    detail = f"<p>{description}</p>" if description else ""
    return f'<div class="empty">{icon(symbol)}<strong>{title}</strong>{detail}</div>'


def task_fields(task=None):
    creating = task is None
    task = task or {"id": "", "summary": "", "areas": []}
    areas = escape(", ".join(task["areas"]))
    title = escape(task.get("title", ""))
    description = escape(task.get("description", ""))
    plan = escape(task.get("plan", ""))
    checklist = escape("\n".join(
        f"[{'x' if item['done'] else ' '}] {item['text']}" for item in task.get("checklist", [])
    ))
    return f"""
<label>{tr('Title')}<input name="title" maxlength="160" value="{title}"></label>
<label>{tr('Summary')}<textarea name="summary" rows="3" maxlength="600" required placeholder="{tr('What is changing and why?')}">{escape(task["summary"])}</textarea></label>
<label>{tr('Affected areas')}<input name="areas" maxlength="1700" value="{areas}" placeholder="summer, delivery">
<small>{tr('Separate with commas. Koordinator uses these keys to find related work.')}</small></label>
{f'<details class="action"><summary>{tr('Description, plan and checklist')}</summary>' if creating else ""}
<label>{tr('Full description')}<textarea name="description" maxlength="32000" rows="5" placeholder="Markdown">{description}</textarea></label>
<label>{tr('Plan')}<textarea name="plan" maxlength="32000" rows="5" placeholder="Markdown">{plan}</textarea></label>
<label>{tr('Checklist')}<textarea name="checklist" rows="4" placeholder="[ ] {tr('Checklist item')}">{checklist}</textarea>
<small>{tr('One item per line. Use')} [x] {tr('to mark an item as complete.')}</small></label>{"</details>" if creating else ""}"""


def creation_dialog(user, members):
    options = option_items([("", tr('Me')), *((name, person(name)) for name in members if name != user)], "")
    return f"""<dialog id="new-task" aria-labelledby="new-title">
<div class="dialog-head"><h2 id="new-title">{tr('New task')}</h2><button type="button" class="icon-button" data-close aria-label="{tr('Close')}">×</button></div>
<form method="post" data-edit>
{hidden("action", "claim")}
<label>{tr('Task ID')}<input name="task_id" required maxlength="64" placeholder="{tr('For example, summer-mail')}"></label>
<label>{tr('Assignee')}<select name="assignee">{options}</select></label>
{task_fields()}
<div class="form-actions"><button class="button primary">{tr('Create task')}</button></div>
</form></dialog>"""


def task_table(project, tasks, clean):
    if not tasks:
        return empty(
            tr('No tasks yet') if clean else tr('No results'),
            tr('Project tasks will appear here.') if clean else tr('Try changing the search or filters.'),
            'tasks' if clean else 'search',
        )
    rows = []
    for task in tasks:
        areas = "".join(f'<code>{escape(area)}</code>' for area in task["areas"][:3])
        remaining = len(task["areas"]) - 3
        if remaining > 0:
            areas += f'<small>+{remaining}</small>'
        overlaps = len(task["overlaps"])
        markers = []
        if overlaps:
            markers.append(f'<a class="overlap" aria-label="{tr('Overlaps')} · {overlaps}" href="{link(project, view="overlaps")}#pair-{escape(task["id"])}">{icon("overlaps")} {overlaps}</a>')
        if task["merge_requests"]:
            markers.append(f'<span>MR · {len(task["merge_requests"])}</span>')
        meta = "".join(markers)
        rows.append(f"""
<tr>
<td class="ref">{escape(task["id"])}</td>
<td><a class="task-name" href="{link(project, task=task["id"])}">{escape(task["title"] or task["summary"])}</a>
{meta}</td>
<td class="area"><div class="tags">{areas}</div></td>
<td><span class="owner">{person(task["owner"])}</span></td>
<td>{pill(task["status"])}</td>
<td>{time_label(task["updated_at"])}</td>
</tr>""")
    return f"""<div class="table-scroll"><table>
<thead><tr><th>ID</th><th>{tr('Task')}</th><th>{tr('Area')}</th><th>{tr('Assignee')}</th><th>{tr('Status')}</th><th>{tr('Updated')}</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>"""


def question_card(project, question, user, *, may_close=False, direct=False, can_write=True):
    message = escape(question["message"])
    items = [f'<p class="question-text">{message}</p>']
    for key, label in (("reply", tr('Reply')), ("decision", tr('Decision'))):
        if question[key]:
            author = question["decided_by"] if key == "decision" else question["recipient"]
            byline = f" · {person(author)}" if author else ""
            items.append(f'<div class="note {key}"><strong>{label}{byline}</strong><p>{escape(question[key])}</p></div>')
    if not direct:
        items.append(f'<a class="open-question" href="{link(project, question=question["id"])}">{tr('Open question')} №{question["id"]} →</a>')
    actions = []
    if can_write and not question["decision"]:
        if question["sender"] == user or may_close:
            actions.append(("close", tr('Record decision')))
        if question["recipient"] == user and not question["reply"]:
            actions.append(("reply", tr('Reply to question')))
    for action, label in actions:
        expanded = " open" if direct and action == actions[0][0] else ""
        items.append(f"""<details class="action"{expanded}>
<summary>{label}</summary>
<form method="post" data-edit>
{hidden("action", action)}{hidden("question_id", question["id"])}
<label>{label}<textarea name="text" required maxlength="600" rows="3"></textarea></label>
<div class="form-actions"><button class="button primary">{tr('Save')}</button></div>
</form>
</details>""")
    task_links = " · ".join(
        f'<a href="{link(project, task=task_id)}">#{escape(task_id)}</a>'
        for task_id in (question["source"], question["target"]) if task_id
    )
    state = ""
    if not question["decision"]:
        if question["recipient"] == user and not question["reply"]:
            state = f'<b class="pending">{tr('Waiting for your reply')}</b>'
        elif question["reply"]:
            state = f'<b class="pending">{tr('Answered')}</b>'
    tasks = f'<div class="question-tasks">{task_links}</div>' if task_links else ""
    return f"""<article class="question" data-question="{question["id"]}">
<div class="question-meta"><code>{escape(question["area"])}</code>{time_label(question["updated_at"])}</div>
<div class="people">{state}{person(question["sender"])} <span>→</span> {person(question["recipient"])}</div>
{tasks}
{''.join(items)}
</article>"""


def is_markdown(item):
    return item["media_type"].lower() == "text/markdown" or item["name"].lower().endswith((".md", ".markdown"))


def question_materials(project, question, tasks, selected_preview):
    groups = []
    for task in tasks:
        files = []
        for item in task["attachments"]:
            download = link(project, task=task["id"], attachment=item["id"])
            title = escape(item["name"])
            if is_markdown(item):
                selected = selected_preview is not None and (task["id"], item["id"]) == (
                    selected_preview["task_id"], selected_preview["id"],
                )
                if selected:
                    close = link(project, question=question["id"])
                    title = f'<a href="{close}#question-materials" aria-current="true" aria-label="{tr('Close preview')} {title}">{title}</a>'
                else:
                    preview = link(project, question=question["id"], preview=item["id"])
                    title = f'<a href="{preview}#file-preview">{title}</a>'
            files.append(f'<li><span>{title}</span> <a class="download-link" href="{download}">{tr('Download')}</a></li>')
        plan = (
            f'<details class="action"><summary>{tr('Read plan')}</summary>'
            f'<div class="markdown">{MARKDOWN.render(task["plan"])}</div></details>'
            if task["plan"] else ""
        )
        task_link = link(project, task=task["id"])
        title = escape(task["title"] or task["summary"])
        file_list = f'<ul class="attachment-list">{"".join(files)}</ul>' if files else ""
        groups.append(f'<div class="material-group"><a href="{task_link}">{title}</a>{file_list}{plan}</div>')
    return f'<aside class="panel" id="question-materials"><div class="panel-top"><h2>{tr('Plan and files')}</h2></div>{"".join(groups)}</aside>'


def markdown_preview(project, question_id, item):
    limit = 256 * 1024
    visible = item["content"][:limit].decode("utf-8-sig", errors="replace")
    cut = f'<p class="muted">{tr('Showing the first 256 KiB. Download the file for the full text.')}</p>' if item["size"] > limit else ""
    download = link(project, task=item["task_id"], attachment=item["id"])
    close = link(project, question=question_id)
    return f"""<section class="panel file-preview" id="file-preview">
<div class="panel-top"><h2>{escape(item["name"])}</h2><div class="file-preview-actions">
<a href="{download}">{tr('Download file')}</a>
<a class="button secondary" href="{close}#question-materials">{tr('Close preview')}</a>
</div></div>
<div class="detail-content markdown">{cut}{MARKDOWN.render(visible)}</div>
</section>"""


def task_materials(project, task, can_edit):
    sections = [
        f'<h3>{label}</h3><div class="markdown">{MARKDOWN.render(task[key])}</div>'
        for key, label in (("description", tr('Description')), ("plan", tr('Plan'))) if task[key]
    ]
    checklist = []
    for index, item in enumerate(task["checklist"]):
        done = item["done"]
        text = escape(item["text"])
        label = tr('Uncheck') if done else tr('Mark complete')
        marker = "☑" if done else "☐"
        if can_edit:
            toggle = f"""<form method="post">
{hidden("action", "checklist")}{hidden("task_id", task["id"])}{hidden("revision", task["revision"])}
{hidden("index", index)}{hidden("done", "false" if done else "true")}
<button type="submit" class="icon-button" aria-label="{label} · {text}" aria-pressed="{str(done).lower()}">{marker}</button>
</form>"""
        else:
            status = tr('Complete') if done else tr('Incomplete')
            toggle = f'<span role="img" aria-label="{status}">{marker}</span>'
        checklist.append(f'<li>{toggle}<span>{text}</span></li>')
    if checklist:
        sections.append(f'<h3>{tr('Checklist')}</h3><ul class="checklist">{"".join(checklist)}</ul>')

    files = "".join(
        f'<li><a href="{link(project, task=task["id"], attachment=item["id"])}">{escape(item["name"])}</a>'
        f' <small>{escape(item["media_type"])} · {item["size"]:,} {tr('B')}</small></li>'
        for item in task.get("attachments", [])
    )
    if files or can_edit:
        sections.append(f'<h3>{tr('Attachments')}</h3>')
    if files:
        sections.append(f'<ul class="attachment-list">{files}</ul>')
    if can_edit:
        sections.append(f"""<form method="post" enctype="multipart/form-data" data-edit>
{hidden("action", "attachment")}{hidden("task_id", task["id"])}
<label>{tr('File up to 2 MiB')}<input type="file" name="file" required></label>
<button class="button secondary">{tr('Attach')}</button></form>""")
    return "".join(sections)


def direct_question_form(user, members):
    if len(members) < 2:
        return ""
    options = option_items([(name, person(name)) for name in members if name != user], "")
    return f"""<details class="action ask">
<summary>{tr('Ask a teammate')}</summary>
<form data-edit method="post">
{hidden("action", "ask")}
<label>{tr('To')}<select name="recipient" required><option value="">{tr('Search teammates')}</option>{options}</select></label>
<label>{tr('Area')}<input name="area" required maxlength="96" placeholder="summer"></label>
<label>{tr('Question')}<textarea name="message" rows="3" maxlength="600" required></textarea></label>
<div class="form-actions"><button class="button primary">{tr('Send')}</button></div>
</form></details>"""


def task_detail(project, task, user, tasks, questions, editing, *, may_close=False, can_write=True, review=False):
    status = task["status"]
    heading_action = ""
    if can_write and task["owner"] == user:
        heading_action = f'<a class="button secondary" href="{link(project, task=task["id"], edit="1")}">{tr('Edit')}</a>'
    if can_write and editing and task["owner"] == user:
        options = "".join(
            f'<option value="{key}"{" selected" if key == status else ""}>{tr(label)}</option>'
            for key, label in STATUS.items()
        )
        merge_requests = escape("\n".join(task["merge_requests"]))
        blocker = escape(task["blocker"] or "")
        return f"""<section class="panel detail">
<div class="panel-top"><h2>{tr('Edit task')}</h2><a href="{link(project, task=task["id"])}">{tr('Cancel')}</a></div>
<form method="post" class="edit-form" data-edit>
{hidden("action", "update")}{hidden("task_id", task["id"])}{hidden("revision", task["revision"])}
{task_fields(task)}<label>{tr('Status')}<select name="status">{options}</select></label>
<label>{tr('Blocker')}<input name="blocker" maxlength="600" value="{blocker}" placeholder="{tr('What is blocking progress?')}"></label>
<label>{tr('GitLab merge requests')}<textarea name="merge_requests" rows="3" placeholder="{tr('One link per line')}">{merge_requests}</textarea></label>
<div class="form-actions"><button class="button primary">{tr('Save changes')}</button></div>
</form></section>"""
    tags = "".join(f'<code>{escape(area)}</code>' for area in task["areas"]) or f"<span>{tr('No areas specified')}</span>"
    mrs = "".join(
        f'<a class="mr" href="{escape(url)}" target="_blank" rel="noopener noreferrer">MR !{escape(url.rsplit("/", 1)[-1])}</a>'
        for url in task["merge_requests"]
    ) or f"<span>{tr('No links yet')}</span>"
    blocker = f'<div class="note warning"><strong>{tr('Blocker')}</strong><p>{escape(task["blocker"])}</p></div>' if task["blocker"] else ""
    related = "".join(
        f'<li><a href="{link(project, task=match["task_id"])}">#{escape(match["task_id"])}</a>'
        f'<span>{escape(", ".join(match["areas"]))}</span></li>' for match in task["overlaps"]
    )
    peers = [item for item in tasks if item["owner"] != user and item["status"] != "done"]
    ask = ""
    if can_write and task["owner"] == user and status != "done" and peers:
        options = "".join(f'<option value="{escape(item["id"])}">#{escape(item["id"])} · {person(item["owner"])}</option>' for item in peers)
        ask = f"""<details class="action ask">
<summary>{tr('Ask a question')}</summary>
<form data-edit method="post">
{hidden("action", "ask")}{hidden("source", task["id"])}
<label>{tr('Related task')}<select name="target" data-search="{tr('Search tasks')}">{options}</select></label>
<label>{tr('Area')}<input name="area" required maxlength="96" placeholder="summer"></label>
<label>{tr('Question')}<textarea name="message" rows="3" maxlength="600" required></textarea></label>
<div class="form-actions"><button class="button primary">{tr('Send')}</button></div>
</form></details>"""
    review_link = (f'<a href="{link(project, view="office", section="runs")}#run-{escape(task["id"])}">'
                   f'{tr('Go to review')} →</a>') if review else ""
    question_list = "".join(question_card(project, question, user, can_write=can_write, may_close=may_close) for question in questions)
    mr_section = f'<h3>{tr('Merge requests')}</h3><div class="tags">{mrs}</div>' if task["merge_requests"] else ""
    return f"""<div class="detail-grid">
<section class="panel detail">
<div class="panel-top"><div class="task-meta">#{escape(task["id"])}</div>{heading_action}</div>
<div class="detail-content">
<h2>{escape(task["title"] or task["summary"])}</h2>
{f'<p>{escape(task["summary"])}</p>' if task["title"] else ""}
<div class="detail-meta"><span class="owner"><span class="avatar small">{initials(task["owner"])}</span>{person(task["owner"])}</span>
{pill(status)}{time_label(task["updated_at"])}{review_link}</div>
{blocker}
{task_materials(project, task, can_write and task["owner"] == user)}
<h3>{tr('Affected areas')}</h3><div class="tags">{tags}</div>
{mr_section}
<h3>{tr('Overlaps')}</h3>{f'<ul class="related">{related}</ul>' if related else f'<p class="muted">{tr('No overlaps yet.')}</p>'}
</div>
</section>
<section class="panel"><div class="panel-top"><h2>{tr('Task questions')}</h2></div>
{ask}{question_list or empty(tr('No questions yet'), tr('Questions, replies and decisions for this task appear here.'))}
</section></div>"""


def option_items(items, selected):
    return "".join(
        f'<option value="{escape(key)}"{" selected" if key == selected else ""}>{label}</option>'
        for key, label in items
    )


def work_list(project, view, tasks, questions, query, owner, status):
    owners = [("", tr('All assignees')), *((name, person(name)) for name in sorted({task["owner"] for task in tasks}))]
    matching = [
        task for task in tasks if (not owner or task["owner"] == owner) and
        query.casefold() in " ".join((task["id"], task["title"], task["summary"], *task["areas"])).casefold()
    ]
    active = sum(task["status"] == "active" for task in matching)
    blocked = sum(task["status"] == "blocked" for task in matching)
    shown = [task for task in matching if not status or task["status"] == status]
    if view == "archive":
        metrics = ""
        secondary = ""
        statuses = ""
    else:
        metrics = "".join(
            f'<a href="{link(project, view=view, status=value, owner=owner, q=query)}"'
            f'{" aria-current=page" if status == value else ""}>{label} <b>{count}</b></a>'
            for value, label, count in (("", tr('All'), len(matching)), ("active", tr('In progress'), active),
                                        ("blocked", tr('Blockers'), blocked))
        )
        metrics = f'<div class="tabs">{metrics}</div>'
        preview = "".join(
            f'<a class="question-preview" href="{link(project, question=item["id"])}"><code>{escape(item["area"])}</code>'
            f'<b>№{item["id"]}</b><p>{escape(item["message"])}</p><span>{person(item["sender"])} → {person(item["recipient"])}</span></a>'
            for item in questions[:3]
        )
        secondary = f"""<aside class="panel questions-aside">
<div class="panel-top"><h2>{tr('Open questions')}</h2><a href="{link(project, view="questions")}">{tr('All')} →</a></div>
{preview or empty(tr('All caught up'), tr('No open questions in this project.'))}
</aside>"""
        statuses = hidden("status", status)
    reset = f'<a href="{link(project, view=view)}">{tr('Reset')}</a>' if query or owner or status else ""
    filters = f"""<form method="get" class="filters" role="search">
{hidden("project", project)}{hidden("view", view)}
<label class="search"><span aria-hidden="true">{icon("search")}</span><input name="q" type="search" aria-label="{tr('Search tasks')}" placeholder="ID, {tr('description or area')}" value="{escape(query)}" maxlength="120"></label>
<select name="owner" aria-label="{tr('Assignee')}">{option_items(owners, owner)}</select>{statuses}
<button class="button secondary">{tr('Search')}</button>{reset}
</form>"""
    return f"""<div class="work-grid{" full" if not secondary else ""}">
<section class="panel tasks"><div class="tools">{metrics}{filters}</div>
{task_table(project, shown, not (query or owner or status))}</section>
{secondary}</div>"""


def app_page(project, projects, user, snapshot, selected, detail, query, owner, status, editing, notice, error,
             *, question=None, materials=(), preview=None, may_close=False, members=(), organization=None, permissions=None, focus=None):
    can_write = permissions is None or "write" in permissions
    can_assign = permissions is None or "assign" in permissions
    create_button = ('<button class="button primary" type="button" data-open-task>'
                     f'<strong aria-hidden="true">+</strong> {tr('New task')}</button>') if can_write else ""
    heading = f"{tr('Question')} №{question['id']}" if question else tr('Task details') if detail else tr(VIEWS[selected])
    if question and question["decision"]:
        selected = "decisions"
    ask_button = ""
    description = ""
    if detail:
        description = f'<a href="{link(project, view="tasks")}">← {tr('Back to tasks')}</a>'
    elif question:
        description = f'<a href="{link(project, view=selected)}">← {tr(VIEWS[selected])}</a>'
    elif selected == "overlaps":
        description = tr('These tasks share an area. Compare their requirements and ask a teammate about any differences.')
    if question and materials:
        description += f' · <a href="#question-materials">{tr('Plan and files')}</a>'
    if question:
        card = question_card(project, question, user, can_write=can_write, may_close=may_close, direct=True)
        content = f'<section class="panel question-list">{card}</section>'
        if materials:
            content = f'<div class="detail-grid">{content}{question_materials(project, question, materials, preview)}</div>'
        if preview:
            content += markdown_preview(project, question["id"], preview)
    elif detail:
        content = task_detail(
            project, detail["tasks"][0], user, snapshot["tasks"], detail["questions"], editing, may_close=may_close,
            can_write=can_write, review=detail.get("review", False),
        )
    elif selected == "inbox":
        content = inbox(project, user, snapshot, focus, create_button)
    elif selected == "overlaps":
        content = intersections(project, snapshot, user, can_write)
    elif selected in ("questions", "decisions"):
        closed = selected == "decisions"
        questions = snapshot["questions"]
        if closed:
            questions = [
                q for q in questions
                if query.casefold() in " ".join(str(v or "") for v in q.values()).casefold()
            ]
        else:
            questions = sorted(questions, key=lambda q: q["recipient"] != user or bool(q["reply"]))
        items = "".join(question_card(project, q, user, can_write=can_write, may_close=may_close) for q in questions)
        ask_button = direct_question_form(user, members) if can_write and not closed else ""
        ask = ""
        blank = empty(tr('No open questions'), tr('Questions from teammates will appear here.'))
        if closed:
            ask = f"""<form class="filters" role="search">{hidden("view", selected)}{hidden("project", project)}
<label class="search">{icon("search")}<input type="search" name="q" value="{escape(query)}"
placeholder="{tr('Decision text, teammate or task')}" aria-label="{tr('Search decisions')}" maxlength="120"></label>
<button class="button secondary">{tr('Search')}</button></form>"""
            blank = empty(tr('No decisions'), tr('Try a different search.') if query else tr('Decisions on questions will appear here.'), 'decisions')
        content = f'<section class="panel question-list">{ask}{items or blank}</section>'
    else:
        content = work_list(project, selected, snapshot["tasks"], snapshot["questions"], query, owner, status)
    flash = f'<div class="flash{" failure" if error else ""}" data-flash role="status">{escape(error or notice)}</div>' if (error or notice) else ""
    sidebar = menu(project, projects, user, selected, organization)
    intro = "" if selected == "inbox" else f"""<div class="page-heading"><div><h1>{heading}</h1>
{f"<p>{description}</p>" if description else ""}</div>
{create_button if selected == "tasks" and not detail else ""}{ask_button}</div>"""
    return page(f"""<main class="container">
{intro}
{flash}<div data-live>{content}</div>
<footer class="page-footer"><span><i></i> {tr('Refreshes every 12 seconds')}</span><span data-updated data-fresh="{tr('Just now')}" data-offline="{tr('Offline')}"></span></footer>
</main>{creation_dialog(user, members if can_assign else ()) if can_write and selected in ("tasks", "inbox") and not detail else ""}""", f"{heading} · {LABELS.get(project, project)}", navigation=sidebar)


def icon(key):
    paths = {
        "inbox": "M3 13 6 5h12l3 8v6H3z M3 13h5l2 3h4l2-3h5",
        "tasks": "M3 6l2 2 4-5M12 6h9M3 16l2 2 4-5m3 3h9",
        "questions": "M3 4h18v13H9l-6 4z M7 9h10M7 12h6",
        "decisions": "M5 3h14v18l-7-4-7 4z M9 10l2 2 4-5",
        "runs": "M5 4h14v17H5z M9 3h6v4H9z M8 14l3 3 5-6",
        "archive": "M3 4h18v5H3z M5 9v11h14V9 M10 13h4",
        "documents": "M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14",
        "findings": "M5 21V4h15l-4 5 4 5H5",
        "summary": "M13 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M2 20a7 6 0 0 1 14 0 M16 5q6 3 0 6m2 4q4 1 4 5",
        "events": "M3 10a9 9 0 1 1 1 7 M3 5v5h5 M12 7v5l4 2",
        "ai": "M3 7h18M3 17h18M8 4v6m8 4v6",
        "drive": "M3 6h7l2 2h9v12H3z",
        "memory": "M4 5h16v14H4z M8 9h8 M8 13h5",
        "access": "M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3 M12 14v3",
        "menu": "M4 6h16M4 12h16M4 18h16",
        "prev": "M15 5l-7 7 7 7",
        "next": "M9 5l7 7-7 7",
        "logout": "M12 4H4v16h8M9 12h12m-5-5 5 5-5 5",

        "overlaps": "M15 12a6.5 6.5 0 1 1-13 0 6.5 6.5 0 1 1 13 0 M22 12a6.5 6.5 0 1 1-13 0 6.5 6.5 0 1 1 13 0",
        "search": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6",
    }
    return (f'<svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" '
            f'stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round">'
            f'<path d="{paths[key]}"/></svg>')


def menu(project, projects, user, selected, organization):
    options = option_items([(k, escape(LABELS.get(k, k))) for k in projects], project)

    def entry(key, label, **params):
        current = ' aria-current="page"' if selected == key else ""
        return f'<a href="{link(project, **params)}"{current}>{icon(key)}<span>{label}</span></a>'

    primary = ("inbox", "tasks", "decisions") if organization else ("tasks", "questions", "decisions")
    nav = "".join(entry(k, tr(VIEWS[k]), view=k) for k in primary)
    extras = "".join(entry(k, tr(v), view=k) for k, v in VIEWS.items() if k not in primary and k != "inbox")
    search = ""
    switch = ""
    if organization:
        from koordinator.office import SECTIONS
        title, admin = organization
        switch = f'<a class="switch" href="/">{escape(title)} <span>⇄</span></a>'
        nav += entry("drive", tr("Drive"), view="drive")
        nav += entry("runs", tr(SECTIONS["runs"]), view="office", section="runs")
        search = f'<a data-project-search href="{link(project, view="search")}">{tr("Search project")} <small>⌘ K</small></a>'
        extras = entry("memory", tr("Work contexts"), view="memory") + extras
        extras += f'<small>{tr("Workflows and knowledge")}</small>'
        extras += "".join(entry(k, tr(v), view="office", section=k) for k, v in SECTIONS.items() if k != "runs")
        extras += f'<small>{tr("Settings")}</small>'
        extras += f'<a href="connect?project={project}">{icon("access")}<span>{tr("Connect your AI")}</span></a>'
        extras += entry("ai", tr("AI providers"), view="ai")
        extras += "<!--project-settings-->"
        if admin:
            options += f'<option value="" data-create-project>+ {tr("New project")}</option>'
            extras += f'<a href="team?project={project}">{icon("access")}<span>{tr("Organization settings")}</span></a>'
    if selected in ("team", "connect"):
        extras = extras.replace(f'<a href="{selected}', f'<a aria-current="page" href="{selected}')
    return f"""<aside class="rail" data-user="{escape(user)}" data-view="{escape(selected)}">
<a class="brand" href="{link(project)}"><img src="/assets/logo-light.svg" alt="Koordinator" width="145"></a>
<nav class="primary-nav" aria-label="{tr('Workspace navigation')}">{nav}</nav>
<details class="more"><summary>{icon("menu")}{tr('Menu')}</summary></details>
<div class="drawer"><nav>{extras}</nav>
{language_picker()}
<div class="profile"><a href="{link(project, account="1")}" title="{tr('My profile')}">{person(user)} · {tr("My profile")}</a>
<form method="post"><button class="logout" name="action" value="logout" aria-label="{tr('Sign out')}" title="{tr('Sign out')}">{icon('logout')}</button></form></div>
</div></aside>
<header class="ws-top"><button class="ws-menu" type="button" aria-label="{tr('Menu')}" aria-expanded="false"></button>{switch}
<form class="project-picker" method="get">
<select id="project" name="project" aria-label="{tr('Project')}">{options}</select>
<noscript><button class="button secondary">{tr('Open')}</button></noscript></form>{search}</header>"""


def intersections(project, snapshot, user, can_write):
    tasks = {t["id"]: t for t in snapshot["tasks"]}
    def by_pair(questions):
        result = {}
        for question in questions:
            key = frozenset((question["source"], question["target"])), question["area"]
            result.setdefault(key, question)
        return result

    pending = by_pair(snapshot["questions"])
    resolved = by_pair(snapshot["decisions"])
    seen = set()
    cards = []
    for task in tasks.values():
        for match in task["overlaps"]:
            other = tasks[match["task_id"]]
            if task["id"] > other["id"]:
                continue
            left, right = (other, task) if other["owner"] == user else (task, other)
            pair = {left["id"], right["id"]}
            anchors = "".join(f'<span id="pair-{escape(k)}"></span>' for k in sorted(pair - seen))
            seen.update(pair)
            comparison = "".join(
                f'<div><small>{person(t["owner"])} · #{escape(t["id"])}</small>'
                f'<h3><a href="{link(project, task=t["id"])}">{escape(t["title"] or t["summary"])}</a></h3>'
                f'<p>{escape(t["summary"]) if t["title"] else ""}</p></div>'
                for t in (left, right)
            )
            actions = []
            for area in match["areas"]:
                key = frozenset(pair), area
                existing = pending.get(key)
                decision = resolved.get(key)
                action = ""
                if existing:
                    action = f'<a href="{link(project, question=existing["id"])}">{escape(existing["message"])} →</a>'
                elif can_write and left["owner"] == user and right["owner"] != user:
                    action = f"""<details class="action"><summary>{tr('Ask a question')}</summary>
<form method="post" data-edit>{hidden("action", "ask")}{hidden("source", left["id"])}
{hidden("target", right["id"])}{hidden("area", area)}
<label>{tr('Question for')} {person(right["owner"])}<textarea name="message" maxlength="600" required></textarea></label>
<button class="button primary">{tr('Send')}</button></form></details>"""
                if decision:
                    action = (f'<a class="agreed" href="{link(project, question=decision["id"])}">'
                              f'<b>{tr('Decision')} · {person(decision["decided_by"] or decision["sender"])}</b>'
                              f'{escape(decision["decision"])}</a>' + action)
                actions.append(f'<div class="pair-action"><code>{escape(area)}</code><div>{action}</div></div>')
            cards.append(f'<article class="panel pair">{anchors}<div class="comparison">{comparison}{icon("overlaps")}</div>{"".join(actions)}</article>')
    return "".join(cards) or empty(tr('No overlaps'), tr('Use the same area key on related tasks.'), 'overlaps')


def inbox(project, user, snapshot, focus, create_button):
    tasks = {task["id"]: task for task in snapshot["tasks"]}
    items = []
    for q in snapshot["questions"]:
        deciding = q["sender"] == user
        items.append((f'q-{q["id"]}', tr("Your decision") if deciding else tr("Question"),
                      q["recipient"] if deciding else q["sender"], q["message"], q))
    for run in snapshot["reviews"]:
        task = tasks[run["task_id"]]
        items.append(("r-" + task["id"], tr("Review"), run["owner"], task["title"] or task["summary"], run))

    selected = next((item for item in items if item[0] == focus), None)
    active = selected or (items[0] if items else None)
    rows = []
    for key, label, author, title, _ in items:
        current = ' aria-current="true"' if key == active[0] else ""
        rows.append(f"""<a href="{link(project, view="inbox", focus=key)}"{current}>
<small>{label} <span>{person(author)}</span></small><strong>{escape(title)}</strong></a>""")
    tools = f'<a href="{link(project, view="questions")}">{tr("All questions")} →</a>'
    if not active:
        mine = "".join(
            f'<a href="{link(project, task=t["id"])}"><code>{escape(t["id"])}</code>'
            f'{escape(t["title"] or t["summary"])}</a>' for t in tasks.values()
        )
        return f"""<section class="quiet"><div class="panel-top"><h1>{tr('Inbox')}</h1>{tools}</div>
{empty(tr('Nothing needs your attention'), tr('No pending replies, decisions or reviews.'), 'inbox')}
<div class="panel-top"><h2>{tr('My tasks')}</h2>{create_button}</div>
{mine or empty(tr('No tasks yet'), symbol='tasks')}</section>"""

    key, label, author, title, item = active
    if key.startswith("q-"):
        body = inbox_question(project, item, tasks)
    else:
        body = inbox_review(project, item)
    index = items.index(active)
    controls = ""
    for offset, symbol in ((-1, "prev"), (1, "next")):
        if 0 <= index + offset < len(items):
            target = items[index + offset]
            controls += (f'<a href="{link(project, view="inbox", focus=target[0])}" '
                         f'aria-label="{escape(target[3])}" title="{escape(target[3])}">{icon(symbol)}</a>')
    return f"""<div class="inbox{" focused" if selected else ""}">
<section class="queue"><h1>{tr('Inbox')} <sup>{len(items)}</sup></h1>
<nav>{"".join(rows)}</nav>{tools}</section>
<article class="reader">
<div class="reader-head"><a class="back" href="{link(project, view="inbox")}">← {tr('Back to inbox')}</a>
<div class="byline">{label} <span>{person(author)}</span></div>
<div class="paging">{index + 1} / {len(items)} {controls}</div></div>
<h2>{escape(title)}</h2>{body}
</article></div>"""


def inbox_question(project, question, tasks):
    reply = question["reply"]
    action = "close" if reply else "reply"
    label = tr("Record decision") if reply else tr("Reply to question")
    prompt = tr("What did you decide?") if reply else tr("Write your reply")
    context = []
    for key in ("source", "target"):
        task = tasks.get(question[key])
        if task:
            summary = f'<p>{escape(task["summary"])}</p>' if task["title"] else ""
            context.append(f"""<a href="{link(project, task=task["id"])}">
<small>{person(task["owner"])} · {escape(task["id"])}</small>
<strong>{escape(task["title"] or task["summary"])}</strong>{summary}</a>""")
    quote = f'<blockquote><small>{tr("Reply")} · {person(question["recipient"])}</small>{escape(reply)}</blockquote>' if reply else ""
    return f"""<div class="sources">{"".join(context)}</div>{quote}
<form data-edit method="post">
{hidden("action", action)}{hidden("question_id", question["id"])}{hidden("inbox", "1")}
<label>{prompt}<textarea required maxlength="600" rows="3" name="text"></textarea></label>
<div class="form-actions"><a href="{link(project, question=question["id"])}">{tr('Open discussion')}</a>
<button class="button primary">{label}</button></div></form>"""


def inbox_review(project, run):
    from koordinator.office import form
    task, version = run["task_id"], run["revision"]
    extra = hidden("inbox", "1")
    if run["submitted_revision"] == run["task_revision"]:
        approve = form("approve", task, version, extra=extra)
    else:
        approve = f'<p class="warning">{tr("This task changed after submission. Request a new review.")}</p>'
    send_back = form("return", task, version, prompt=tr("What needs to change?"), extra=extra)
    stage = run["body"].splitlines()[run["step"]]
    return f"""<a href="{link(project, task=task)}">{escape(task)}</a> · {escape(stage)}
<blockquote>{escape(run["evidence"] or "")}</blockquote>{approve}
<details class="action"><summary>{tr('Request changes')}</summary>{send_back}</details>"""
