"""Browser forms for personal invitations and moderated join links."""
from html import escape as e

import anyio
from psycopg.errors import UniqueViolation
from starlette.responses import HTMLResponse, RedirectResponse

from koordinator import invitations as invites
from koordinator.dashboard_views import page
from koordinator.i18n import tr


def access_fields(org, scope=None):
    projects = "".join(f"<option>{e(project)}</option>" for project in sorted(org.entries) if scope is None or project == scope)
    roles = "".join(f'<option value="{role}">{tr(label)}</option>' for role, label in invites.ROLES.items())
    return f"""<div class="invite-fields"><label>{tr('Project')}<select name="project">{projects}</select></label>
        <label>{tr('Role')}<select name="role">{roles}</select></label></div>"""


async def handle(request, org, actor, fields, session, headers):
    action = fields.get("invite_action")
    project, role = fields.get("project", ""), fields.get("role", "")
    if action == "delegate":
        from koordinator.team import delegate, TOOLS
        delegate(org, actor, project, fields.get("agent", ""), [key for key in TOOLS if key in fields],
                 fields.get("limit"))
    elif action in ("personal", "shared"):
        recipient = fields.get("email", "").strip() if action == "personal" and invites.mail_enabled() else ""
        if action == "personal":
            token, _ = invites.create(org, actor, project, role, recipient or None)
        else:
            token, _ = invites.create(org, actor)
        url = str(request.base_url) + "join/" + token
        result = await anyio.to_thread.run_sync(invites.deliver, recipient, org.title, url)
        notice = {"link": "Copy the link now. It is only shown once.", "sent": "Invitation sent.",
                  "failed": "Email delivery failed. Share this link privately."}[result]
        session["new_invite"] = (url, notice)
    elif action in ("approve", "decline", "revoke"):
        item = fields.get("item", "")
        if not item.isdecimal() or len(item) > 18:
            raise ValueError("Request already processed.")
        invites.manage_request(org, actor, action, int(item), project, role)
    else:
        raise ValueError("Check the project and role.")
    return RedirectResponse("team", 303, headers=headers)


def panel(directory, org, session):
    with directory.path.connection() as db:
        links = db.execute("""SELECT id,project,role,recipient,created_at,scope_project FROM invitation
                              WHERE org=? AND active ORDER BY id DESC""", (org.key,)).fetchall()
        pending = db.execute("""SELECT r.id,r.username,r.invitation_id,i.scope_project FROM join_request r
                                JOIN invitation i ON i.id=r.invitation_id
                                WHERE i.org=? AND i.active ORDER BY r.id""", (org.key,)).fetchall()
    result = ""
    if new := session.pop("new_invite", None):
        url, notice = new
        result = f"""<section class="invite-result" role="status"><strong>{tr(notice)}</strong>
            <div class="invite-fields"><input aria-label="{tr('Invitation link')}" readonly value="{e(url)}">
            <button type="button" class="button secondary" data-copy-link data-done="{tr('Copied')}">{tr('Copy link')}</button></div>
            <p>{tr('The recipient needs a connection to this server before opening the link.')}</p></section>"""
    email = ""
    button = tr("Create personal link")
    if invites.mail_enabled():
        email = f'<label>{tr("Email (optional)")}<input type="email" name="email" maxlength="254"></label>'
        button = tr("Send or create link")
    fields = access_fields(org)
    cards = f"""<div class="office-grid invitations">
        <section class="panel office-card"><h2>{tr('Invite a teammate')}</h2>
        <p>{tr('Anyone with this private link can use it once to join with the selected role.')}</p>
        <form class="office-form" method="post">{fields}{email}
        <button class="button primary" name="invite_action" value="personal">{button}</button></form></section>
        <section class="panel office-card"><h2>{tr('Join link')}</h2>
        <p>{tr('Share one link with your team. Each person requests access. You choose their role when you approve.')}</p>
        <form class="office-form" method="post">
        <button class="button secondary" name="invite_action" value="shared">{tr('Create join link')}</button>
        </form></section></div>"""
    queue = f"<h2>{tr('Join requests')}</h2>" if pending else ""
    for item, name, link, scope in pending:
        queue += f"""<form method="post" class="invite-row"><strong>{e(name)} · {tr('Join link')} #{link}</strong>
          <input type="hidden" name="item" value="{item}">{access_fields(org, scope)}
          <button class="button primary" name="invite_action" value="approve">{tr('Approve')}</button>
          <button class="button secondary" name="invite_action" value="decline">{tr('Decline')}</button></form>"""
    active = f"<h2>{tr('Active links')}</h2>" if links else ""
    for item, project, role, recipient, created, scope in links:
        label = f"{e(project)} · {tr(invites.ROLES[role])}" if project else tr("Join link") + (f" · {e(scope)}" if scope else "")
        active += f"""<form method="post" class="invite-row">
            <span>#{item} · {label} · {e(recipient or '')} {created:%Y-%m-%d %H:%M}</span>
            <input type="hidden" name="item" value="{item}">
            <button class="button secondary" name="invite_action" value="revoke">{tr('Revoke link')}</button></form>"""
    return result + cards + queue + active


async def join(request, directory, headers):
    token = request.path_params["token"]
    headers = {**headers, "Referrer-Policy": "no-referrer"}

    def render(title, content="", status=200):
        return HTMLResponse(page(f"""<main class="login"><aside class="login-brand"><strong>Koordinator</strong></aside>
            <section class="login-card"><h1>{e(title)}</h1>{content}
            <p><a href="/">{tr('Log in')}</a></p></section></main>""", title, "login-page"), status, headers=headers)

    with directory.path.connection() as db:
        try:
            link = invites.lookup(db, token)
        except ValueError as exc:
            return render(tr(str(exc)), status=404)
    org = directory.orgs[link["org"]]
    error = ""
    if request.method == "POST":
        async with request.form(max_fields=2, max_files=0) as form:
            try:
                async with directory.accounts.hash_workers:
                    admitted = await anyio.to_thread.run_sync(
                        invites.accept, directory, token, form.get("username", "").strip().lower(), form.get("password", ""))
                return render(tr("Access granted. Sign in to continue.") if admitted else
                              tr("Request submitted. Sign in after your administrator approves it."))
            except UniqueViolation:
                error = tr("Username taken or request already pending.")
            except ValueError as exc:
                error = tr(str(exc))
    description = (f'{e(link["project"])} · {tr(invites.ROLES[link["role"]])}' if link["project"]
                   else tr("An administrator will review your request."))
    action = tr("Join workspace") if link["project"] else tr("Request access")
    return render(org.title, f"""<p>{description}</p>
        <p>{tr('Choose a username and password, or use your existing account on this server.')}</p>
        <p role="alert">{e(error)}</p><form method="post">
        <label>{tr('Username')}<input name="username" autocomplete="username" required maxlength="63"></label>
        <label>{tr('Password')}<input name="password" type="password" autocomplete="new-password" required
        minlength="12" maxlength="256" placeholder="{tr('At least 12 characters')}"></label>
        <button class="button primary">{action}</button></form>""", 422 if error else 200)


def delegation_panel(org, actor):
    from koordinator.workspace import rights

    forms = []
    for project, store in sorted(org.entries.items()):
        with store.connection() as db:
            rows = db.execute("""SELECT a.login,d.can_list,d.can_invite,d.can_review,d.max_role
                                 FROM access a LEFT JOIN team_delegate d ON a.login=d.agent
                                 WHERE a.role='agent' AND a.sponsor=? ORDER BY a.login""", (actor,)).fetchall()
            for row in rows:
                if "write" not in rights(db, row["login"]):
                    continue
                choices = "".join(
                    f'<label><input type="checkbox" name="{key}" {"checked" if row["can_"+key] else ""}> {tr(title)}</label>'
                    for key, title in (("list", "View members"), ("invite", "Manage invitations"),
                                       ("review", "Review join requests")))
                roles = "".join(
                    f'<option value="{key}" {"selected" if row["max_role"] == key else ""}>{tr(label)}</option>'
                    for key, label in invites.ROLES.items())
                forms.append(f"""<form method="post" class="invite-row agent-grants">
                    <strong>{e(row['login'])} · {e(project)}</strong>
                    <input type="hidden" name="project" value="{e(project)}">
                    <input type="hidden" name="agent" value="{e(row['login'])}">{choices}
                    <label>{tr('Highest role to grant')}<select name="limit">{roles}</select></label>
                    <button class="button secondary" name="invite_action" value="delegate">{tr('Save')}</button></form>""")
    if not forms:
        return ""
    return f"""<h2>{tr('Delegate to my AI')}</h2>
        <p>{tr('Choose what each agent may do. Clear all options to revoke delegation.')}</p>{''.join(forms)}"""
