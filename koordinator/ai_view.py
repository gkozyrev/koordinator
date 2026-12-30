"""Portal controls for operator-provisioned profiles. Never render service credentials."""
import json
from html import escape
from urllib.parse import urlencode

from starlette.responses import HTMLResponse, RedirectResponse, Response

from koordinator import ai_gateway as gateway
from koordinator.authorization import require
from koordinator.dashboard_views import menu, page
from koordinator.i18n import tr
from koordinator.memory.access import Access
from koordinator.store import CoordinationError

MODES = {"off": "Disabled", "local": "Local only", "approved": "Approved providers"}
CONTEXT_MODES = {"inherit": "Use project settings", "off": "Disabled", "local": "Local only"}


def select(name, choices, current):
    options = "".join(f'<option value="{escape(key)}" {"selected" if key == current else ""}>'
                      f'{escape(title)}</option>' for key, title in choices.items())
    return f'<select name="{name}">{options}</select>'


def save(store, admin, form):
    with store.connection(write=True) as db:
        if form["action"] == "ai_routes":
            require(admin)
            gateway.configure(db, form["mode"], {op: form.get(op, "") for op in gateway.OPERATIONS}, form["budget"])
        else:
            require(form["action"] == "ai_context" and form["mode"] in CONTEXT_MODES)
            item = Access(db, store.user).get(form["context"], "share")
            require(item["kind"] == "context")
            db.execute("""INSERT INTO ai_context VALUES(?,?) ON CONFLICT(resource)
                          DO UPDATE SET mode=excluded.mode""", (item["id"], form["mode"]))


def usage(db):
    rows = db.execute(f"""SELECT operation,profile,model,count(*),sum(input_tokens),sum(output_tokens),
                    sum(estimated_usd),count(*) FILTER(WHERE status='failed'),
                    count(*) FILTER(WHERE estimated_usd IS NULL)
                    FROM ai_usage WHERE {gateway.MONTH} GROUP BY operation,profile,model ORDER BY 1,2,3""")
    lines = []
    total = 0
    missing = 0
    for op, profile, model, count, inputs, outputs, cost, failed, unknown in rows:
        total += cost or 0
        missing += unknown
        values = (tr(gateway.OPERATIONS[op]), profile, model, count, inputs, outputs, cost, failed)
        lines.append("<tr>" + "".join(f'<td>{escape(str(v)) if v is not None else "—"}</td>' for v in values) + "</tr>")
    if not lines:
        return f'<p>{tr("No model calls this month.")}</p>'
    head = "".join(f'<th>{tr(k)}</th>' for k in ("Operation", "Profile", "Model", "Calls", "Input tokens",
                                                "Output tokens", "Estimated USD", "Failed"))
    return f"""<p>{tr('Estimated USD')} <b>{total:.6f}</b> · {tr('Unpriced calls')} {missing}</p>
        <div class="markdown-table"><table><thead><tr>{head}</tr></thead><tbody>{"".join(lines)}</tbody></table></div>
        <small>{tr("Tokens are reported by providers. Estimates include reservations for unconfirmed calls.")}</small>"""


def controls(db, current):
    try:
        active = gateway.profiles(db)
    except (CoordinationError, TypeError, ValueError):
        return f'<p class="flash failure">{tr("Invalid provider configuration")}</p>'
    options = []
    for op, label in gateway.OPERATIONS.items():
        choices = {"": tr("Disabled")}
        for name, config in active.items():
            if op in config["operations"]:
                location = tr("Local") if config["local"] else tr("External")
                choices[name] = f'{name} · {config["model"]} · {location}'
        value = gateway.selected(current["routes"], active, op)
        if value not in choices:
            choices[value] = value + " · " + tr("Unavailable")
        options.append(f'<label data-operation="{op}"><span>{tr(label)}</span>{select(op, choices, value)}</label>')
    notice = "" if active else f'<p>{tr("No profiles configured. Set KOORDINATOR_PROVIDERS on the server.")}</p>'
    org, project = db.execute("SELECT org,project FROM binding").fetchone()
    example = {org: {project: {"ai": {
        "flash": {"provider": "deepseek", "token": "REPLACE_IN_PRIVATE_FILE",
                  "operations": ["classification", "files", "vision", "search"]},
        "local": {"provider": "ollama", "model": "YOUR_LOCAL_MODEL", "operations": ["files", "classification"]}
    }}}}
    setup = f"""<details class="ai-setup"><summary>{tr('Set up DeepSeek or Ollama')}</summary>
        <p>{tr('Merge these profiles into the private KOORDINATOR_PROVIDERS file. Keep only the profiles you use.')}</p>
        <pre>{escape(json.dumps(example, indent=2))}</pre></details>"""
    budget = current["monthly_usd"]
    return f"""<section class="panel ai-routing" data-tab="{tr("Models")}">
        <div class="ai-section-title"><h2>{tr("Project routing")}</h2>{setup}</div>{notice}
        <form method="post" class="ai-grid" data-edit>
        <div class="ai-policy">
          <label>{tr("Project policy")}{select("mode", {k: tr(v) for k,v in MODES.items()},current["mode"])}</label>
          <label>{tr("Monthly budget in USD")}<input type="number" step="any" min="0" name="budget"
            placeholder="{tr('Unlimited')}" value="{'' if budget is None else budget}"></label>
        </div>
        <small>{tr("A budget requires configured rates. Local only permits loopback endpoints.")}</small>
        <div class="ai-routes">{"".join(options)}</div>
        <button class="button primary" name="action" value="ai_routes">{tr("Save")}</button></form></section>
        <section class="panel" data-tab="{tr('Usage')}"><h2>{tr("Usage this month (UTC)")}</h2>{usage(db)}</section>"""


def view(store, project, org, available, admin, form, headers):
    if form:
        try:
            save(store, admin, form)
        except (CoordinationError, TypeError, KeyError, ValueError):
            return Response(tr("Unable to save AI settings"), 403, headers=headers)
        return RedirectResponse("?" + urlencode({"project": project, "view": "ai"}), 303, headers=headers)
    with store.connection() as db:
        current = gateway.policy(db)
        access = Access(db, store.user)
        body = controls(db, current) if admin else f'<p>{tr("Project policy")} · {tr(MODES[current["mode"]])}</p>'
        modes = dict(db.execute("SELECT resource,mode FROM ai_context"))
        controls_html = []
        for item in access.visible("context"):
            key = item["id"]
            if access.decision(key, "share"):
                choices = {k: tr(v) for k, v in CONTEXT_MODES.items()}
                controls_html.append(f"""<form method="post" class="ai-grid">
                    <input type="hidden" name="context" value="{key}">
                    <label>{escape(item['title'])}{select("mode",choices,modes.get(key,"inherit"))}</label>
                    <button class="button secondary" name="action" value="ai_context">{tr('Save')}</button></form>""")
        if controls_html:
            body += f"""<section class="panel ai-contexts" data-tab="{tr('Work contexts')}"><h2>{tr('My work contexts')}</h2>
                <p>{tr('A context can further restrict project settings.')}</p>{"".join(controls_html)}</section>"""
    title = tr("AI providers")
    sidebar = menu(project, available, store.user, "ai", (org.title, admin))
    return HTMLResponse(page(f"""<main class="container ai-settings">
        <div class="page-heading"><h1>{title}</h1></div>{body}</main>""", title, navigation=sidebar), headers=headers)
