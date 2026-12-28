from html import escape

from starlette.responses import HTMLResponse, RedirectResponse

from koordinator.dashboard_views import page
from koordinator.store import CoordinationError


SECTIONS = {"runs": "Процессы", "documents": "База знаний", "findings": "Замечания",
            "summary": "Команда", "events": "Журнал"}
LABELS = {"process": "Процесс", "knowledge": "Знание", "rule": "Регламент", "publish": "Утвердить",
          "submit": "Передать на проверку", "approve": "Согласовать", "return": "Вернуть",
          "start": "Запустить", "report": "Добавить замечание", "correct": "Описать исправление",
          "verify": "Подтвердить проверку", "transfer": "Передать задачу"}


def navigation(project, title):
    return f'<a href="?project={project}&amp;view=office">Процессы и знания</a><a href="/">⇄ {escape(title)}</a>'


def e(value):
    return escape(str(value))


def form(action, subject=None, version=0, ref=0, prompt="Комментарий", label="Задача", extra=""):
    field = (f'<label>{label}<input required name="subject" maxlength="160"></label>' if subject is None
             else f'<input type="hidden" name="subject" value="{e(subject)}">')
    text = f'<label>{prompt}<textarea required maxlength="8000" name="text"></textarea></label>' if prompt else ""
    return f"""<form method="post" class="office-form" data-edit>
    <input type="hidden" name="action" value="office"><input type="hidden" name="operation" value="{action}">
    <input type="hidden" name="version" value="{version}"><input type="hidden" name="ref" value="{ref}">
    {field}{extra}{text}<button class="button secondary">{LABELS[action]}</button></form>"""


def office(store, project, title, submitted, params, headers):
    section = params.get("section", "runs")
    if section not in SECTIONS:
        section = "runs"
    base = f"?project={project}&amp;view=office&amp;section="
    error = ""
    if submitted:
        try:
            store.apply(submitted["operation"], submitted["subject"], submitted.get("text", ""),
                        int(submitted["version"]), int(submitted.get("previous") or submitted["ref"]))
            return RedirectResponse(base.replace("&amp;", "&") + section, 303, headers=headers)
        except (ValueError, KeyError, CoordinationError) as exc:
            error = e(exc) if isinstance(exc, CoordinationError) else "Проверьте поля"
    data = store.overview()
    lead = "manage" in data["permissions"]
    write = "write" in data["permissions"]
    nav = "".join(f'<a href="{base}{k}" {"aria-current=page" if k == section else ""}>{v}</a>'
                  for k, v in SECTIONS.items())
    cards = []

    def card(heading, body):
        cards.append(f'<section class="panel office-card"><h2>{heading}</h2>{body}</section>')

    docs = data["documents"]
    if section == "documents":
        if write:
            for kind in (["process"] if lead else []) + ["rule", "knowledge"]:
                card("Новый документ · " + LABELS[kind], form(kind, label="Название",
                     prompt="Каждый этап с новой строки" if kind == "process" else "Содержание"))
        seen = set()
        for d in docs:
            key = d["kind"], d["title"]
            body = f'<p>{e(d["author"])} · {e(d["approved_by"] or "Черновик")}</p><pre>{e(d["body"])}</pre>'
            if d["finding"]:
                body += f'<p>По замечанию №{d["finding"]}</p>'
            if lead and not d["approved_by"]:
                body += form("publish", d["id"], prompt="")
            if key not in seen and write and (lead or d["kind"] != "process"):
                body += '<details><summary>Предложить новую версию</summary>' + form(*key, d["version"]) + "</details>"
            seen.add(key)
            card(f'{LABELS[d["kind"]]} · {e(d["title"])} · v{d["version"]}', body)
    elif section == "runs":
        if lead:
            seen = set()
            for d in docs:
                if d["kind"] == "process" and d["approved_by"] and d["title"] not in seen:
                    seen.add(d["title"])
                    card(f'{e(d["title"])} · v{d["version"]}', form("start", ref=d["id"], prompt=""))
        for r in data["runs"]:
            stages = r["body"].splitlines()
            done = r["step"] == len(stages)
            stage = "Все этапы согласованы" if done else e(stages[r["step"]])
            task = e(r["task_id"])
            body = f'<a href="?project={project}&amp;task={task}">{task}</a> · {e(r["owner"])}<h3>{stage}</h3>'
            body += f'<pre>{e(r["evidence"] or "")}</pre>'
            if r["waiting"]:
                body += "<p>На согласовании</p>"
                if lead:
                    if r["owner"] != store.user:
                        body += form("approve", task, r["revision"])
                    body += form("return", task, r["revision"])
            elif not done and write and r["owner"] == store.user:
                body += form("submit", task, r["revision"], prompt="Результат и подтверждение")
            card(f'{e(r["title"])} · v{r["version"]}', body)
    elif section == "findings":
        if write:
            card("Новое замечание", form("report", prompt="Что нужно исправить",
                 extra='<label>Повтор замечания № (необязательно)<input type="number" min="1" name="previous"></label>'))
        for f in data["findings"]:
            body = f'<p>{e(f["author"])} · {e(f["issue"])}</p><pre>{e(f["correction"] or "")}</pre>'
            if f["previous"]:
                body += f'<p>Повтор №{f["previous"]}</p>'
            if f["verified_by"]:
                body += f'<p>Проверил {e(f["verified_by"])}</p>'
            elif write:
                body += form("correct", f["id"], prompt="Причина и исправление владельцем задачи")
                if lead and f["correction"]:
                    body += form("verify", f["id"])
            if write:
                body += ('<details><summary>Предложить регламент</summary>' +
                         form("rule", ref=f["id"], label="Новый регламент", prompt="Текст правила") + "</details>")
            card(f'№{f["id"]} · {e(f["task_id"])}', body)
    elif section == "summary":
        for m in data["members"]:
            card(e(m["login"]), f'<p>{e(m["role"])} · {e(m["sponsor"] or "—")} · '
                 f'{"Разрешён" if m["active"] else "Отключён"}</p>')
        for row in data["summary"]:
            card(e(row["owner"]), f'{e(row["status"])} · {row["total"]}')
        if lead:
            for task in store.snapshot(store.user)["tasks"]:
                card(e(task["id"]), form("transfer", task["id"], task["revision"], prompt="Логин нового владельца"))
    else:
        for ev in data["events"]:
            card(f'{e(ev["actor"])} · {e(LABELS.get(ev["action"], ev["action"]))} · {e(ev["subject"])}',
                 f'<p>{e(ev["at"])} · {e(ev["sponsor"] or "")}</p><pre>{e(ev["note"])}</pre>')
    content = "".join(cards) or '<p>Здесь пока нет записей. Процессы создаются в разделе «База знаний».</p>'
    return HTMLResponse(page(f"""<div class="shell"><aside class="sidebar"><a class="brand" href="/"><span class="brand-icon" aria-hidden="true"></span>{e(title)}</a>
        <nav><a href="?project={project}">← Задачи</a>{nav}</nav></aside><div class="workspace">
        <main class="container"><p>{e(project)} / {e(store.user)}</p><h1>{SECTIONS[section]}</h1>
        {f'<p class="flash failure">{error}</p>' if error else ''}
        <div class="office-grid">{content}</div></main></div></div>""", SECTIONS[section]),
        status_code=422 if error else 200, headers=headers)


async def manage(request, directory, org, actor, headers):
    people = directory.people(org.key)
    error = ""
    if request.method == "POST":
        async with request.form(max_fields=4, max_files=0) as fields:
            project = fields.get("project")
            login = fields.get("login")
            role = fields.get("role")
            if role == "create":
                try:
                    directory.project(org.key, project)
                except (CoordinationError, ValueError):
                    error = "Проверьте название проекта"
            elif (project not in org.entries or login not in people or actor == login
                  or role not in ("viewer", "worker", "lead", "off")):
                error = "Изменение прав недоступно"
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
                              for value, name in (("off", "Без доступа"), ("viewer", "Наблюдатель"),
                                                  ("worker", "Исполнитель"), ("lead", "Руководитель"),
                                                  ("legacy", "Прежние права")))
            forms.append(f"""<form method="post" class="office-form">
              <input type="hidden" name="project" value="{e(project)}"><input type="hidden" name="login" value="{e(login)}">
              <label>{e(login)}<select name="role">{options}</select></label>
              <button class="button secondary">Сохранить</button></form>""")
        sections.append(f'<section class="panel office-card"><h2>{e(project)}</h2>{"".join(forms)}</section>')
    return HTMLResponse(page(f"""<main class="container"><a href="/">Организации</a> · <a href="./">К задачам</a>
        <h1>{e(org.title)} · Доступ</h1><p>Собственные права недоступны для изменения. Новые аккаунты и агенты
        подключаются локальным оператором.</p><p>{error}</p>
        <form method="post" class="office-form"><input type="hidden" name="role" value="create">
        <label>Новый проект<input required name="project" pattern="[a-z][a-z0-9\\-]{{0,62}}"></label>
        <button class="button primary">Создать</button></form><div class="office-grid">{"".join(sections)}</div>
        </main>""", "Права доступа"), 422 if error else 200, headers=headers)
