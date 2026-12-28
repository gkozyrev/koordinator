"""Local account directory. Each organization owns a separate data directory."""
import hashlib
import re
import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from mcp.server.auth.provider import AccessToken

from koordinator.accounts import WebPasswords
from koordinator.projects import Projects, SLUG
from koordinator.workspace import Workspace, require


class Organization(Projects):
    def __init__(self, path, key, title):
        self.path, self.key, self.title = path, key, title
        self.entries = {}

    def add(self, project, *, existing=False):
        require(re.fullmatch(SLUG, project) and project not in self.entries)
        path = self.path / f"project-{project}.sqlite3"
        if existing:
            with connect(path) as db:
                require(db.execute("SELECT org,project FROM binding").fetchall() == [(self.key, project)],
                        "Project identity mismatch")
        else:
            require(not path.exists(), "Use a fresh project name")
        store = Workspace(path)
        if not existing:
            bind(store, self.key, project)
        self.entries[project] = store
        return self.entries[project]

    def visible(self, user):
        return sorted(project for project in self.entries if user in self.members(project))

    def members(self, name):
        return self.entries[name].members()

    def select(self, user, name):
        available = self.visible(user)
        if name is None and len(available) == 1:
            name = available[0]
        require(name in available, "Project unavailable. Select an available project.")
        return name, self.entries[name].bind(user)

    async def verify_token(self, token):
        digest = hashlib.sha256(token.encode()).hexdigest()
        with connect(self.path / "agents.sqlite3") as db:
            row = db.execute("SELECT login FROM agent WHERE digest=?", (digest,)).fetchone()
        if row and self.visible(row[0]):
            return AccessToken(token=token, client_id=row[0], scopes=[])
        return None


@contextmanager
def connect(path):
    db = sqlite3.connect(path)
    try:
        with db:
            yield db
    finally:
        db.close()


def bind(store, key, project):
    with store.connection(write=True) as db:
        db.execute("CREATE TABLE binding(org TEXT, project TEXT)")
        db.execute("INSERT INTO binding VALUES(?,?)", (key, project))


class Directory:
    def __init__(self, root: Path):
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.root = root
        self.accounts = WebPasswords(root / "identity.sqlite3")
        self.path = root / "directory.sqlite3"
        self.orgs = {}
        with connect(self.path) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS org (key TEXT PRIMARY KEY, title TEXT UNIQUE NOT NULL);
                CREATE TABLE IF NOT EXISTS administrator (org TEXT, login TEXT, PRIMARY KEY(org,login));
                CREATE TABLE IF NOT EXISTS project (org TEXT, name TEXT, PRIMARY KEY(org,name));
                CREATE TABLE IF NOT EXISTS member (org TEXT, username TEXT, login TEXT,
                    PRIMARY KEY(org,username), UNIQUE(org,login));
            """)
            for key, title in db.execute("SELECT key,title FROM org"):
                org = self.orgs[key] = Organization(root / key, key, title)
                for (name,) in db.execute("SELECT name FROM project WHERE org=?", (key,)):
                    require((org.path / f"project-{name}.sqlite3").is_file(), "Missing project storage")
                    org.add(name, existing=True)

    def create(self, title):
        require(0 < len(title.strip()) <= 100)
        key = secrets.token_hex(16)
        with connect(self.path) as db:
            db.execute("INSERT INTO org VALUES (?,?)", (key, title))
            path = self.root / key
            path.mkdir(mode=0o700)
            with connect(path / "agents.sqlite3") as agents:
                agents.execute("CREATE TABLE agent (login TEXT PRIMARY KEY,digest TEXT UNIQUE)")
            self.orgs[key] = Organization(path, key, title)
        return key

    def project(self, key, name):
        require(isinstance(name, str) and re.fullmatch(SLUG, name) and name not in self.orgs[key].entries,
                "Invalid or duplicate project")
        with connect(self.path) as db:
            db.execute("INSERT INTO project VALUES (?,?)", (key, name))
            return self.orgs[key].add(name)

    def import_copy(self, key, name, source):
        from koordinator.rehearsal import snapshot
        require(re.fullmatch(SLUG, name))
        org = self.orgs[key]
        with connect(self.path) as db:
            db.execute("INSERT INTO project VALUES (?,?)", (key, name))
            store, before = snapshot(source, org.path / f"project-{name}.sqlite3")
            with store.connection(write=True) as target:
                target.execute("UPDATE access SET enabled=0")
            bind(store, key, name)
            org.add(name, existing=True)
        return before

    def memberships(self, username):
        with connect(self.path) as db:
            return {key: login for key, login in db.execute(
                "SELECT org,login FROM member WHERE username=?", (username,))
                if key in self.orgs and (self.orgs[key].visible(login) or self.admin(key, login))}

    def admin(self, key, login):
        with connect(self.path) as db:
            return bool(db.execute("SELECT 1 FROM administrator WHERE org=? AND login=?", (key, login)).fetchone())

    def administrator(self, key, login, enabled):
        with connect(self.path) as db:
            require(db.execute("SELECT 1 FROM member WHERE org=? AND login=?", (key, login)).fetchone())
            if enabled:
                db.execute("INSERT OR IGNORE INTO administrator VALUES(?,?)", (key, login))
            else:
                db.execute("DELETE FROM administrator WHERE org=? AND login=?", (key, login))

    def people(self, key):
        with connect(self.path) as db:
            return [r[0] for r in db.execute("SELECT login FROM member WHERE org=? ORDER BY login", (key,))]

    def grant(self, key, project, login, role, *, username=None, sponsor=None, expires=None):
        require(re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,63}", login))
        org = self.orgs[key]
        token = None
        with connect(self.path) as db, connect(org.path / "agents.sqlite3") as agents:
            db.execute("BEGIN IMMEDIATE")
            person = db.execute("SELECT username FROM member WHERE org=? AND login=?", (key, login)).fetchone()
            agent = agents.execute("SELECT login FROM agent WHERE login=?", (login,)).fetchone()
            if role == "agent":
                require(not person and not username)
                if not agent:
                    token = secrets.token_hex(32)
                    agents.execute("INSERT INTO agent VALUES (?,?)", (login, hashlib.sha256(token.encode()).hexdigest()))
            else:
                require(not agent and username and self.accounts.version(username))
                if person:
                    require(person[0] == username)
                else:
                    db.execute("INSERT INTO member VALUES (?,?,?)", (key, username, login))
            org.entries[project].grant("@operator", login, role, sponsor, expires)
        return token

    def revoke(self, key, project, login):
        store = self.orgs[key].entries[project]
        with store.connection() as db:
            row = db.execute("SELECT * FROM access WHERE login=?", (login,)).fetchone()
            require(row)
        store.grant("@operator", login, row["role"], row["sponsor"], row["expires"], enabled=False)
