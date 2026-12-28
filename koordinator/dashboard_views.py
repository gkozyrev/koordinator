from datetime import datetime
from html import escape
from urllib.parse import urlencode

from markdown_it import MarkdownIt
from markdown_it.renderer import RendererHTML


STATUS = {"active": "В работе", "blocked": "Блокер", "done": "Завершена"}
VIEWS = {"tasks": "Задачи", "questions": "Вопросы", "archive": "Архив"}
LABELS = {"default": "Default"}
class DocumentRenderer(RendererHTML):
    def table_open(self, tokens, idx, options, env):
        return ('<div class="markdown-table" tabindex="0" role="region" aria-label="Таблица">'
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
MARKDOWN.enable(["table", "strikethrough"]).disable("image")


def page(body, title="Koordinator", body_class=""):
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#111c32">
<title>{escape(title)} · Koordinator</title>
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/assets/app.css">
<script src="/assets/app.js" defer></script>
</head>
<body class="{body_class}">{body}</body>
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
    return f'<time datetime="{machine}" title="{machine}">{parsed:%d.%m}<span class="time-of-day">{parsed:%H:%M} UTC</span></time>'


def hidden(name, value):
    return f'<input type="hidden" name="{name}" value="{escape(str(value), quote=True)}">'


def pill(status):
    return f'<span class="pill {status}"><i></i>{STATUS[status]}</span>'


def empty(title, description):
    return f'<div class="empty"><span aria-hidden="true">◇</span><strong>{title}</strong><p>{description}</p></div>'


def task_fields(task=None):
    task = task or {"id": "", "summary": "", "areas": []}
    areas = escape(", ".join(task["areas"]))
    title = escape(task.get("title", ""))
    description = escape(task.get("description", ""))
    plan = escape(task.get("plan", ""))
    checklist = escape("\n".join(
        f"[{'x' if item['done'] else ' '}] {item['text']}" for item in task.get("checklist", [])
    ))
    return f"""
<label>Название<input name="title" maxlength="160" value="{title}"></label>
<label>Краткое описание<textarea name="summary" rows="3" maxlength="600" required placeholder="Что меняется и зачем">{escape(task["summary"])}</textarea></label>
<label>Затронутые области<input name="areas" maxlength="1700" value="{areas}" placeholder="api:payouts.status, admin:payouts">
<small>Разделяй запятыми. По этим ключам координатор ищет пересечения.</small></label>
<label>Полное описание<textarea name="description" maxlength="32000" rows="5" placeholder="Markdown">{description}</textarea></label>
<label>План<textarea name="plan" maxlength="32000" rows="5" placeholder="Markdown">{plan}</textarea></label>
<label>Чеклист<textarea name="checklist" rows="4" placeholder="[ ] Пункт плана">{checklist}</textarea>
<small>Один пункт на строку. Отметка [x] означает, что пункт выполнен.</small></label>"""


def creation_dialog(user, members):
    options = option_items([("", "Я"), *((name, person(name)) for name in members if name != user)], "")
    return f"""<dialog id="new-task" aria-labelledby="new-title">
<div class="dialog-head"><h2 id="new-title">Новая задача</h2><button type="button" class="icon-button" data-close aria-label="Закрыть">×</button></div>
<form method="post" data-edit>
{hidden("action", "claim")}
<label>ID задачи<input name="task_id" required maxlength="64" placeholder="Например, review-summer-offer"></label>
<label>Исполнитель<select name="assignee">{options}</select></label>
{task_fields()}
<div class="form-actions"><button class="button primary">Создать задачу</button></div>
</form></dialog>"""


def task_table(project, tasks, clean):
    if not tasks:
        return empty(
            "Задач пока нет" if clean else "Ничего не найдено",
            "Здесь появятся задачи проекта." if clean else "Попробуй изменить поиск или фильтры.",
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
            markers.append(f'<span class="overlap">Пересечения · {overlaps}</span>')
        if task["merge_requests"]:
            markers.append(f'<span>MR · {len(task["merge_requests"])}</span>')
        meta = "".join(markers)
        rows.append(f"""
<tr>
<td><a class="task-name" href="{link(project, task=task["id"])}">{escape(task["title"] or task["summary"])}</a>
<div class="task-meta"><span>#{escape(task["id"])}</span>{meta}</div>
<div class="tags">{areas}</div></td>
<td><span class="owner"><span class="avatar small" aria-hidden="true">{initials(task["owner"])}</span>{person(task["owner"])}</span></td>
<td>{pill(task["status"])}</td>
<td>{time_label(task["updated_at"])}</td>
</tr>""")
    return f"""<div class="table-scroll"><table>
<thead><tr><th>Задача</th><th>Исполнитель</th><th>Статус</th><th>Обновлена</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>"""


def question_card(project, question, user, *, may_close=False, direct=False):
    message = escape(question["message"])
    items = [f'<p class="question-text">{message}</p>']
    for key, label in (("reply", "Ответ"), ("decision", "Решение")):
        if question[key]:
            author = question["decided_by"] if key == "decision" else question["recipient"]
            byline = f" · {person(author)}" if author else ""
            items.append(f'<div class="note"><strong>{label}{byline}</strong><p>{escape(question[key])}</p></div>')
    actions = []
    if not question["decision"]:
        if question["sender"] == user or may_close:
            actions.append(("close", "Записать решение"))
        if question["recipient"] == user and not question["reply"]:
            actions.append(("reply", "Ответить"))
    for action, label in actions:
        expanded = " open" if direct and action == actions[0][0] else ""
        items.append(f"""<details class="action"{expanded}>
<summary>{label}</summary>
<form method="post" data-edit>
{hidden("action", action)}{hidden("question_id", question["id"])}
<label>{label}<textarea name="text" required maxlength="600" rows="3"></textarea></label>
<div class="form-actions"><button class="button primary">Сохранить</button></div>
</form>
</details>""")
    task_links = " · ".join(
        f'<a href="{link(project, task=task_id)}">#{escape(task_id)}</a>'
        for task_id in (question["source"], question["target"]) if task_id
    )
    tasks = f'<div class="question-tasks">{task_links}</div>' if task_links else ""
    return f"""<article class="question">
<div class="question-meta"><code>{escape(question["area"])}</code>{time_label(question["updated_at"])}</div>
<div class="people">{person(question["sender"])} <span>→</span> {person(question["recipient"])}</div>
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
                    title = f'<a href="{close}#question-materials" aria-current="true" aria-label="Закрыть предпросмотр {title}">{title}</a>'
                else:
                    preview = link(project, question=question["id"], preview=item["id"])
                    title = f'<a href="{preview}#file-preview">{title}</a>'
            files.append(f'<li><span>{title}</span> <a class="download-link" href="{download}">Скачать</a></li>')
        plan = (
            f'<details class="action"><summary>Читать план</summary>'
            f'<div class="markdown">{MARKDOWN.render(task["plan"])}</div></details>'
            if task["plan"] else ""
        )
        task_link = link(project, task=task["id"])
        title = escape(task["title"] or task["summary"])
        file_list = f'<ul class="attachment-list">{"".join(files)}</ul>' if files else ""
        groups.append(f'<div class="material-group"><a href="{task_link}">{title}</a>{file_list}{plan}</div>')
    return f'<aside class="panel" id="question-materials"><div class="panel-top"><h2>План и файлы</h2></div>{"".join(groups)}</aside>'


def markdown_preview(project, question_id, item):
    limit = 256 * 1024
    visible = item["content"][:limit].decode("utf-8-sig", errors="replace")
    cut = '<p class="muted">Показаны первые 256 КиБ. Полный текст доступен для скачивания.</p>' if item["size"] > limit else ""
    download = link(project, task=item["task_id"], attachment=item["id"])
    close = link(project, question=question_id)
    return f"""<section class="panel file-preview" id="file-preview">
<div class="panel-top"><h2>{escape(item["name"])}</h2><div class="file-preview-actions">
<a href="{download}">Скачать файл</a>
<a class="button secondary" href="{close}#question-materials">Закрыть предпросмотр</a>
</div></div>
<div class="detail-content markdown">{cut}{MARKDOWN.render(visible)}</div>
</section>"""


def task_materials(project, task, can_edit):
    sections = [
        f'<h3>{label}</h3><div class="markdown">{MARKDOWN.render(task[key])}</div>'
        for key, label in (("description", "Описание"), ("plan", "План")) if task[key]
    ]
    checklist = []
    for index, item in enumerate(task["checklist"]):
        done = item["done"]
        text = escape(item["text"])
        label = "Снять отметку" if done else "Отметить выполненным"
        marker = "☑" if done else "☐"
        if can_edit:
            toggle = f"""<form method="post">
{hidden("action", "checklist")}{hidden("task_id", task["id"])}{hidden("revision", task["revision"])}
{hidden("index", index)}{hidden("done", "false" if done else "true")}
<button type="submit" class="icon-button" aria-label="{label} · {text}" aria-pressed="{str(done).lower()}">{marker}</button>
</form>"""
        else:
            status = "Выполнено" if done else "Не выполнено"
            toggle = f'<span role="img" aria-label="{status}">{marker}</span>'
        checklist.append(f'<li>{toggle}<span>{text}</span></li>')
    if checklist:
        sections.append(f'<h3>Чеклист</h3><ul class="checklist">{"".join(checklist)}</ul>')

    files = "".join(
        f'<li><a href="{link(project, task=task["id"], attachment=item["id"])}">{escape(item["name"])}</a>'
        f' <small>{escape(item["media_type"])} · {item["size"]:,} Б</small></li>'
        for item in task.get("attachments", [])
    )
    if files or can_edit:
        sections.append('<h3>Вложения</h3>')
    if files:
        sections.append(f'<ul class="attachment-list">{files}</ul>')
    if can_edit:
        sections.append(f"""<form method="post" enctype="multipart/form-data" data-edit>
{hidden("action", "attachment")}{hidden("task_id", task["id"])}
<label>Файл до 2 МиБ<input type="file" name="file" required></label>
<button class="button secondary">Прикрепить</button></form>""")
    return "".join(sections)


def direct_question_form(user, members):
    if len(members) < 2:
        return ""
    options = option_items([(name, person(name)) for name in members if name != user], "")
    return f"""<details class="action ask">
<summary>Задать вопрос участнику</summary>
<form data-edit method="post">
{hidden("action", "ask")}
<label>Кому<select name="recipient">{options}</select></label>
<label>Область<input name="area" required maxlength="96" placeholder="api:payouts.status"></label>
<label>Вопрос<textarea name="message" rows="3" maxlength="600" required></textarea></label>
<div class="form-actions"><button class="button primary">Отправить</button></div>
</form></details>"""


def task_detail(project, task, user, tasks, questions, editing, *, may_close=False):
    status = task["status"]
    heading_action = ""
    if task["owner"] == user:
        heading_action = f'<a class="button secondary" href="{link(project, task=task["id"], edit="1")}">Редактировать</a>'
    if editing and task["owner"] == user:
        options = "".join(
            f'<option value="{key}"{" selected" if key == status else ""}>{label}</option>'
            for key, label in STATUS.items()
        )
        merge_requests = escape("\n".join(task["merge_requests"]))
        blocker = escape(task["blocker"] or "")
        return f"""<section class="panel detail">
<div class="panel-top"><h2>Редактирование задачи</h2><a href="{link(project, task=task["id"])}">Отмена</a></div>
<form method="post" class="edit-form" data-edit>
{hidden("action", "update")}{hidden("task_id", task["id"])}{hidden("revision", task["revision"])}
{task_fields(task)}<label>Статус<select name="status">{options}</select></label>
<label>Блокер<input name="blocker" maxlength="600" value="{blocker}" placeholder="Что мешает продолжить"></label>
<label>Ссылки на GitLab MR<textarea name="merge_requests" rows="3" placeholder="Одна ссылка на строку">{merge_requests}</textarea></label>
<div class="form-actions"><button class="button primary">Сохранить изменения</button></div>
</form></section>"""
    tags = "".join(f'<code>{escape(area)}</code>' for area in task["areas"]) or "<span>Области не указаны</span>"
    mrs = "".join(
        f'<a class="mr" href="{escape(url)}" target="_blank" rel="noopener noreferrer">MR !{escape(url.rsplit("/", 1)[-1])}</a>'
        for url in task["merge_requests"]
    ) or "<span>Ссылок пока нет</span>"
    blocker = f'<div class="note warning"><strong>Блокер</strong><p>{escape(task["blocker"])}</p></div>' if task["blocker"] else ""
    related = "".join(
        f'<li><a href="{link(project, task=match["task_id"])}">#{escape(match["task_id"])}</a>'
        f'<span>{escape(", ".join(match["areas"]))}</span></li>' for match in task["overlaps"]
    )
    peers = [item for item in tasks if item["owner"] != user and item["status"] != "done"]
    ask = ""
    if task["owner"] == user and status != "done" and peers:
        options = "".join(f'<option value="{escape(item["id"])}">#{escape(item["id"])} · {person(item["owner"])}</option>' for item in peers)
        ask = f"""<details class="action ask">
<summary>Задать вопрос</summary>
<form data-edit method="post">
{hidden("action", "ask")}{hidden("source", task["id"])}
<label>Задача коллеги<select name="target">{options}</select></label>
<label>Область<input name="area" required maxlength="96" placeholder="api:payouts.status"></label>
<label>Вопрос<textarea name="message" rows="3" maxlength="600" required></textarea></label>
<div class="form-actions"><button class="button primary">Отправить</button></div>
</form></details>"""
    question_list = "".join(question_card(project, question, user, may_close=may_close) for question in questions)
    return f"""<div class="detail-grid">
<section class="panel detail">
<div class="panel-top"><div class="task-meta">#{escape(task["id"])}</div>{heading_action}</div>
<div class="detail-content">
<h2>{escape(task["title"] or task["summary"])}</h2>
{f'<p>{escape(task["summary"])}</p>' if task["title"] else ""}
<div class="detail-meta"><span class="owner"><span class="avatar small">{initials(task["owner"])}</span>{person(task["owner"])}</span>
{pill(status)}{time_label(task["updated_at"])}</div>
{blocker}
{task_materials(project, task, task["owner"] == user)}
<h3>Затронутые области</h3><div class="tags">{tags}</div>
<h3>Merge requests</h3><div class="tags">{mrs}</div>
<h3>Пересечения</h3>{f'<ul class="related">{related}</ul>' if related else '<p class="muted">Пересечений пока нет.</p>'}
</div>
</section>
<section class="panel"><div class="panel-top"><h2>Вопросы по задаче</h2></div>
{ask}{question_list or empty("Вопросов пока нет", "Здесь остаются вопросы, ответы и решения по задаче.")}
</section></div>"""


def option_items(items, selected):
    return "".join(
        f'<option value="{escape(key)}"{" selected" if key == selected else ""}>{label}</option>'
        for key, label in items
    )


def work_list(project, view, tasks, questions, query, owner, status):
    active = sum(task["status"] == "active" for task in tasks)
    blocked = sum(task["status"] == "blocked" for task in tasks)
    owners = [("", "Все исполнители"), *((name, person(name)) for name in sorted({task["owner"] for task in tasks}))]
    shown = [
        task for task in tasks if (not owner or task["owner"] == owner) and
        (not status or task["status"] == status) and
        query.casefold() in " ".join((task["id"], task["title"], task["summary"], *task["areas"])).casefold()
    ]
    if view == "archive":
        metrics = ""
        secondary = ""
        statuses = ""
    else:
        metrics = f"""<div class="metrics" aria-label="Сводка">
<div class="metric"><span class="metric-icon active-mark" aria-hidden="true">●</span><span>В работе <strong>{active}</strong></span></div>
<div class="metric"><span class="metric-icon blocked-mark" aria-hidden="true">◆</span><span>Блокеры <strong>{blocked}</strong></span></div>
<div class="metric"><span class="metric-icon question-mark" aria-hidden="true">?</span><span>Открытые вопросы <strong>{len(questions)}</strong></span></div>
</div>"""
        preview = "".join(
            f'<a class="question-preview" href="{link(project, question=item["id"])}"><code>{escape(item["area"])}</code>'
            f'<p>{escape(item["message"])}</p><span>{person(item["sender"])} → {person(item["recipient"])}</span></a>'
            for item in questions[:3]
        )
        secondary = f"""<aside class="panel questions-aside">
<div class="panel-top"><h2>Вопросы</h2><a href="{link(project, view="questions")}">Все вопросы</a></div>
{preview or empty("Всё согласовано", "Открытых вопросов в проекте нет.")}
</aside>"""
        statuses = f'<select name="status" aria-label="Статус">{option_items([("", "Все статусы"), ("active", STATUS["active"]), ("blocked", STATUS["blocked"])], status)}</select>'
    filters = f"""<form method="get" class="filters" role="search">
{hidden("project", project)}{hidden("view", view)}
<label class="search"><span aria-hidden="true">⌕</span><input name="q" type="search" aria-label="Поиск задач" placeholder="ID, описание или область" value="{escape(query)}" maxlength="120"></label>
<select name="owner" aria-label="Исполнитель">{option_items(owners, owner)}</select>{statuses}
<button class="button secondary">Найти</button>
</form>"""
    return f"""{metrics}<div class="work-grid{" full" if not secondary else ""}">
<section class="panel tasks"><div class="panel-top"><h2>{VIEWS[view]}</h2><span class="count">{len(shown)}</span></div>
{filters}{task_table(project, shown, not (query or owner or status))}</section>
{secondary}</div>"""


def app_page(project, projects, user, snapshot, selected, detail, query, owner, status, editing, notice, error,
             *, question=None, materials=(), preview=None, may_close=False, members=(), navigation="", permissions=None):
    name = escape(LABELS.get(project, project))
    project_options = option_items([(item, escape(LABELS.get(item, item))) for item in projects], project)
    selectors = f"""<form class="project-picker" method="get">
<label for="project">Проект</label><div class="project-select"><span>{name[:1].upper()}</span>
<select id="project" name="project">{project_options}</select></div>
<noscript><button class="button secondary">Открыть</button></noscript></form>"""
    icons = {"tasks": "▤", "questions": "□", "archive": "▱"}
    nav = "".join(
        f'<a href="{link(project, view=key if key != "tasks" else "")}"'
        f'{" aria-current=page" if selected == key and not detail else ""}><span aria-hidden="true">{icons[key]}</span>{label}</a>'
        for key, label in VIEWS.items()
    )
    nav += navigation
    can_write = permissions is None or "write" in permissions
    can_assign = permissions is None or "assign" in permissions
    create_button = ('<button class="button primary" type="button" data-open-task>'
                     '<strong aria-hidden="true">+</strong> Новая задача</button>') if can_write else ""
    heading = f"Вопрос №{question['id']}" if question else "Карточка задачи" if detail else VIEWS[selected]
    description = (
        '<a href="' + link(project) + '">К задачам проекта</a>' if detail else
        {"tasks": "Работа команды и пересечения по изменениям.",
         "questions": "Открытые вопросы участников проекта.",
         "archive": "Завершённые задачи и история договорённостей."}[selected]
    )
    if question and materials:
        description = '<a href="#question-materials">План и файлы</a>'
    if question:
        card = question_card(project, question, user, may_close=may_close, direct=True)
        content = f'<section class="panel question-list">{card}</section>'
        if materials:
            content = f'<div class="detail-grid">{content}{question_materials(project, question, materials, preview)}</div>'
        if preview:
            content += markdown_preview(project, question["id"], preview)
    elif detail:
        content = task_detail(
            project, detail["tasks"][0], user, snapshot["tasks"], detail["questions"], editing, may_close=may_close,
        )
    elif selected == "questions":
        items = "".join(question_card(project, q, user, may_close=may_close) for q in snapshot["questions"])
        ask = direct_question_form(user, members)
        content = f'<section class="panel question-list">{ask}{items or empty("Открытых вопросов нет", "Здесь появятся вопросы участников проекта.")}</section>'
    else:
        content = work_list(project, selected, snapshot["tasks"], snapshot["questions"], query, owner, status)
    flash = f'<div class="flash{" failure" if error else ""}" data-flash role="status">{escape(error or notice)}</div>' if (error or notice) else ""
    return page(f"""<div class="shell">
<aside class="sidebar">
<a class="brand" href="{link(project)}"><span class="brand-icon" aria-hidden="true"></span><span>Koordinator</span></a>
{selectors}
<nav aria-label="Рабочие разделы">{nav}</nav>

</aside>
<div class="workspace">
<header class="topbar">
<div class="crumb"><span>Рабочее пространство</span><i>/</i><strong>{name}</strong></div>
<div class="profile"><span class="avatar">{initials(user)}</span><a class="account-link" href="{link(project, account="1")}" title="Сменить пароль">{person(user)}</a>
<form method="post"><button class="logout" name="action" value="logout">Выйти</button></form></div>
</header>
<main class="container">
<div class="page-heading"><div><h1>{heading}</h1><p>{description}</p></div>
{create_button}</div>
{flash}<div data-live>{content}</div>
<footer class="page-footer"><span><i></i> Обновление каждые 12 секунд</span><span data-updated></span></footer>
</main>
</div>
</div>{creation_dialog(user, members if can_assign else ()) if can_write else ""}""", f"{heading} · {LABELS.get(project, project)}")
