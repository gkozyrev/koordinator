"""Project authority shared by the portal, MCP sessions and resource operations."""
from dataclasses import dataclass
from time import time

from koordinator.i18n import tr
from koordinator.store import CoordinationError


ROLES = {
    "viewer": {"read"},
    "worker": {"read", "write", "files"},
    "lead": {"read", "write", "files", "assign", "manage"},
    "legacy": {"read", "write", "files", "assign"},
    "agent": {"read", "write", "attachment_add"},
}


def require(ok, message="Insufficient permissions"):
    if not ok:
        raise CoordinationError(tr(message))


@dataclass(frozen=True)
class Principal:
    login: str
    person: str
    permissions: frozenset[str]

    @property
    def agent(self):
        return self.login != self.person


KEY_OPTIONS = {
    "write": "Write project content",
    "attachment_add": "Attach files to tasks owned by this key",
    "attachment_get": "List and download project task attachments",
    "assign": "Assign new tasks",
    "manage": "View project administration and manage workflows",
}


def key_options(permissions):
    options = set(permissions) & KEY_OPTIONS.keys()
    if "files" in permissions:
        options.update(("attachment_add", "attachment_get"))
    return options


def resolve(db, login, now=None):
    """Reject expired, chained or orphaned agents. Never infer identity from a payload."""
    now = time() if now is None else now

    def active(user):
        row = db.execute("SELECT * FROM access WHERE login=? AND enabled=1",
                         (user,)).fetchone()
        if row and (row["expires"] is None or row["expires"] > now):
            return dict(row)

    row = active(login)
    if row and row["role"] == "agent":
        sponsor = active(row["sponsor"])
        if sponsor and sponsor["role"] != "agent":
            ceiling = ROLES[sponsor["role"]]
            grant = row.get("agent_permissions")
            permissions = set(ROLES["agent"] if grant is None else grant)
            permissions &= key_options(ceiling) | {"read"}
            if "write" not in permissions:
                permissions -= {"attachment_add", "assign", "manage"}
            return Principal(login, row["sponsor"], frozenset(permissions))
    elif row:
        return Principal(login, login, frozenset(ROLES[row["role"]]))
    return Principal(login, login, frozenset())
