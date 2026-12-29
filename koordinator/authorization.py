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
    "agent": {"read", "write"},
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


def resolve(db, login, now=None):
    """Reject expired, chained or orphaned agents. Never infer identity from a payload."""
    now = time() if now is None else now

    def active(user):
        row = db.execute("SELECT role,sponsor,expires FROM access WHERE login=? AND enabled=1",
                         (user,)).fetchone()
        if row and (row[2] is None or row[2] > now):
            return row

    row = active(login)
    if row and row[0] == "agent":
        sponsor = active(row[1])
        if sponsor and sponsor[0] != "agent":
            return Principal(login, row[1], frozenset(ROLES["agent"] & ROLES[sponsor[0]]))
    elif row:
        return Principal(login, login, frozenset(ROLES[row[0]]))
    return Principal(login, login, frozenset())
