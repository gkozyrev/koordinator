"""Organization invitations. Only hashes of bearer links live in the catalog."""
import hashlib
import os
import re
import secrets
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

from koordinator.accounts import password_digest
from koordinator.workspace import Workspace

ROLES = {"viewer": "Viewer", "worker": "Assignee", "lead": "Lead"}


def mail_enabled():
    return bool(os.getenv("KOORDINATOR_SMTP_HOST") and os.getenv("KOORDINATOR_SMTP_FROM"))


def send_invitation(recipient, title, url):
    message = EmailMessage()
    message["From"] = os.environ["KOORDINATOR_SMTP_FROM"]
    message["To"] = recipient
    message["Subject"] = "Koordinator invitation"
    message.set_content(f"You’re invited to {title}. Connect to your team server first. "
                        f"Open this personal link once connected. Do not forward it.\n\n{url}")
    context = ssl.create_default_context()
    with smtplib.SMTP(os.environ["KOORDINATOR_SMTP_HOST"], int(os.getenv("KOORDINATOR_SMTP_PORT", "587")),
                       timeout=10) as smtp:
        smtp.starttls(context=context)
        if user := os.getenv("KOORDINATOR_SMTP_USER"):
            smtp.login(user, Path(os.environ["KOORDINATOR_SMTP_PASSWORD_FILE"]).read_text().rstrip("\r\n"))
        smtp.send_message(message)


def fingerprint(token):
    return hashlib.sha256(token.encode()).hexdigest()


def check_admin(db, key, actor):
    if not db.execute("SELECT 1 FROM administrator WHERE org=? AND login=?", (key, actor)).fetchone():
        raise ValueError("This invitation is no longer available.")


def check_access(org, project, role):
    if project not in org.entries or role not in ROLES:
        raise ValueError("Check the project and role.")


def create(org, actor, project=None, role=None, recipient=None, *, delegated_project=None):
    if project is not None:
        check_access(org, project, role)
    if recipient and (len(recipient) > 254 or not re.fullmatch(r"[a-zA-Z0-9._+%-]+@[a-zA-Z0-9.-]+", recipient)):
        raise ValueError("Check the email address.")
    token = secrets.token_urlsafe(32)
    with org.path.connection(write=True) as db:
        if delegated_project is not None:
            from koordinator.team import authorize
            if project is not None and project != delegated_project:
                raise ValueError("Check the project and role.")
            actor = authorize(db, org, delegated_project, actor,
                              "invite_member" if project else "create_join_link", role)
        check_admin(db, org.key, actor)
        item = db.execute("""INSERT INTO invitation(org,digest,issuer,project,role,recipient,scope_project)
                             VALUES (?,?,?,?,?,?,?) RETURNING id""",
                          (org.key, fingerprint(token), actor, project, role, recipient, delegated_project)).fetchone()[0]
    return token, item


def deliver(recipient, title, url):
    if not recipient or not mail_enabled():
        return "link"
    try:
        send_invitation(recipient, title, url)
        return "sent"
    except (OSError, ValueError, KeyError, RuntimeError):
        return "failed"


def lookup(db, token):
    row = db.execute("SELECT id,org,project,role,issuer FROM invitation WHERE digest=? AND active",
                     (fingerprint(token),)).fetchone()
    if not row:
        raise ValueError("This invitation is no longer available.")
    return row


def add_member(db, org, actor, project, role, username, salt, digest, version):
    check_access(org, project, role)
    if version is None:
        db.execute("INSERT INTO password(username,salt,digest) VALUES (?,?,?)", (username, salt, digest))
    elif not db.execute("SELECT 1 FROM password WHERE username=? AND version=?", (username, version)).fetchone():
        raise ValueError("Account changed. Please request access again.")
    if db.execute("SELECT 1 FROM agent WHERE org=? AND login=?", (org.key, username)).fetchone():
        raise ValueError("Choose a different username.")
    db.execute("INSERT INTO member VALUES (?,?,?)", (org.key, username, username))
    org.entries[project].path.select(db, write=True)
    Workspace.set_access(db, actor, username, role, None, None)


def accept(directory, token, username, password):
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,62}", username):
        raise ValueError("Use lowercase letters, numbers, dots, underscores or hyphens. Start with a letter or number.")
    if not 12 <= len(password) <= 256:
        raise ValueError("Passwords must contain 12 to 256 characters.")
    account = directory.accounts.get(username)
    salt = account[0] if account else secrets.token_bytes(16)
    digest = password_digest(password, salt)
    version = None
    if account:
        if not secrets.compare_digest(account[1], digest):
            raise ValueError("Check your password or choose another username.")
        version = account[2]
        salt = digest = None
    # The catalog write lock serializes redemption, revocation and approval.
    with directory.path.connection(write=True) as db:
        link = lookup(db, token)
        org = directory.orgs[link["org"]]
        if db.execute("SELECT 1 FROM member WHERE org=? AND (username=? OR login=?)",
                      (org.key, username, username)).fetchone():
            raise ValueError("Already a member. Sign in or contact your administrator.")
        if link["project"] is None:
            db.execute("""INSERT INTO join_request(invitation_id,username,salt,digest,account_version)
                          VALUES (?,?,?,?,?)""", (link["id"], username, salt, digest, version))
            return False
        check_admin(db, org.key, link["issuer"])
        db.execute("UPDATE invitation SET active=false WHERE id=?", (link["id"],))
        add_member(db, org, link["issuer"], link["project"], link["role"], username, salt, digest, version)
        return True


def manage_request(org, actor, action, item, project, role, *, delegated=False):
    with org.path.connection(write=True) as db:
        if delegated:
            from koordinator.team import authorize
            tool = {"revoke": "revoke_invitation", "approve": "approve_join_request", "decline": "reject_join_request"}
            actor = authorize(db, org, project, actor, tool[action], role if action == "approve" else None)
        check_admin(db, org.key, actor)
        if action == "revoke":
            link = db.execute("""UPDATE invitation SET active=false WHERE id=? AND org=? AND active
                                 AND (NOT ? OR scope_project=?) RETURNING id""",
                              (item, org.key, delegated, project)).fetchone()
            if not link:
                raise ValueError("This invitation is no longer available.")
            db.execute("DELETE FROM join_request WHERE invitation_id=?", (item,))
            return
        row = db.execute("""DELETE FROM join_request WHERE id=? AND invitation_id IN
                            (SELECT id FROM invitation WHERE org=? AND active AND
                            (scope_project=? OR (NOT ? AND (scope_project IS NULL OR ?='decline'))))
                            RETURNING username,salt,digest,account_version""",
                         (item, org.key, project, delegated, action)).fetchone()
        if not row:
            raise ValueError("Request already processed.")
        if action == "approve":
            add_member(db, org, actor, project, role, *row)
