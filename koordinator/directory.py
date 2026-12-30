"""PostgreSQL account directory and isolated project schemas."""
import hashlib
import re
import secrets
from time import time
from pathlib import Path

from mcp.server.auth.provider import AccessToken

from koordinator.accounts import WebPasswords, password_digest
from koordinator.postgres import Scope
from koordinator.projects import Projects, SLUG
from koordinator.workspace import Workspace, require


class Organization(Projects):
    def __init__(self, path, key, title):
        self.path, self.key, self.title = path, key, title
        self.entries = {}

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
        with self.path.connection() as db:
            row = db.execute("SELECT login FROM agent WHERE org=? AND digest=?", (self.key, digest)).fetchone()
        if row and self.visible(row[0]):
            from koordinator.diagnostics import authenticated
            authenticated(row[0])
            return AccessToken(token=token, client_id=row[0], scopes=[])
        return None


class Directory:
    def __init__(self, root: Path):
        self.root = root
        self.path = Scope(str(root.resolve()))
        self.orgs = {}
        with self.path.connection(write=True) as db:
            self.path.migrate(db, "catalog")
            for key, title in db.execute("SELECT key,title FROM org"):
                self.orgs[key] = Organization(self.path, key, title)
            for key, name in db.execute("SELECT org,name FROM project"):
                scope = self.path.project(key, name)
                scope.migrate(db, "project", existing=True)
                require(db.execute("SELECT org,project FROM binding").fetchall() == [(key, name)],
                        "Project identity mismatch")
                self.orgs[key].entries[name] = Workspace(scope)
        self.accounts = WebPasswords(self.path)

    @staticmethod
    def _empty(db):
        return not db.execute("SELECT 1 FROM org UNION ALL SELECT 1 FROM password LIMIT 1").fetchone()

    def needs_setup(self):
        with self.path.connection() as db:
            return self._empty(db)

    def bootstrap(self, title, login, password):
        """Create the first owner and project atomically, including the project schema."""
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,62}", login):
            raise ValueError("Use lowercase letters, numbers, dots, underscores or hyphens. Start with a letter or number.")
        if not 1 <= len(title) <= 100 or "\0" in title:
            raise ValueError("Enter a workspace name.")
        if not 12 <= len(password) <= 256:
            raise ValueError("Passwords must contain 12 to 256 characters.")
        salt = secrets.token_bytes(16)
        digest = password_digest(password, salt)
        return self._owned_organization(title, login, (salt, digest))

    def server_admin(self, username):
        with self.path.connection() as db:
            return bool(db.execute("SELECT 1 FROM server_administrator WHERE username=?", (username,)).fetchone())

    def set_server_admin(self, username, enabled, *, actor=None):
        with self.path.connection(write=True) as db:
            if actor is not None:
                require(actor != username and db.execute(
                    "SELECT 1 FROM server_administrator WHERE username=?", (actor,)).fetchone())
            require(db.execute("SELECT 1 FROM password WHERE username=?", (username,)).fetchone())
            if enabled:
                db.execute("INSERT INTO server_administrator VALUES (?) ON CONFLICT DO NOTHING", (username,))
            else:
                db.execute("DELETE FROM server_administrator WHERE username=?", (username,))

    def create_organization(self, title, username):
        require(1 <= len(title.strip()) <= 100 and "\0" not in title)
        return self._owned_organization(title.strip(), username)

    def _owned_organization(self, title, login, credentials=None):
        key = secrets.token_hex(16)
        project = "main"
        scope = self.path.project(key, project)
        with self.path.connection(write=True) as db:
            if credentials is not None:
                if not self._empty(db):
                    return None
                db.execute("INSERT INTO password (username,salt,digest) VALUES (?,?,?)", (login, *credentials))
                db.execute("INSERT INTO server_administrator VALUES (?)", (login,))
            else:
                require(db.execute("SELECT 1 FROM server_administrator WHERE username=?", (login,)).fetchone())
            db.execute("INSERT INTO org VALUES (?,?)", (key, title))
            db.execute("INSERT INTO member VALUES (?,?,?)", (key, login, login))
            db.execute("INSERT INTO administrator VALUES (?,?)", (key, login))
            db.execute("INSERT INTO project VALUES (?,?)", (key, project))
            scope.migrate(db, "project", fresh=True)
            db.execute("INSERT INTO binding VALUES(?,?)", (key, project))
            Workspace.set_access(db, "@operator", login, "lead", None, None)
        org = Organization(self.path, key, title)
        org.entries[project] = Workspace(scope)
        self.orgs[key] = org
        return key

    def create(self, title):
        require(0 < len(title.strip()) <= 100)
        key = secrets.token_hex(16)
        with self.path.connection(write=True) as db:
            db.execute("INSERT INTO org VALUES (?,?)", (key, title))
        self.orgs[key] = Organization(self.path, key, title)
        return key

    def project(self, key, name, *, creator=None):
        require(isinstance(name, str) and re.fullmatch(SLUG, name) and name not in self.orgs[key].entries,
                "Invalid or duplicate project")
        return self._create_project(key, name, creator=creator)[0]

    def _create_project(self, key, name, source=None, *, creator=None):
        scope = self.path.project(key, name)
        before = None
        with self.path.connection(write=True) as db:
            if creator is not None:
                require(db.execute("SELECT 1 FROM administrator WHERE org=? AND login=?", (key, creator)).fetchone())
            db.execute("INSERT INTO project VALUES (?,?)", (key, name))
            scope.migrate(db, "project", fresh=True)
            db.execute("INSERT INTO binding VALUES(?,?)", (key, name))
            if creator is not None:
                Workspace.set_access(db, "@operator", creator, "lead")
            if source is not None:
                from koordinator.sqlite_import import legacy_project
                before = legacy_project(source, db)
        store = self.orgs[key].entries[name] = Workspace(scope)
        return store, before

    def import_copy(self, key, name, source):
        require(re.fullmatch(SLUG, name) and isinstance(source, Path))
        return self._create_project(key, name, source)[1]

    def memberships(self, username):
        with self.path.connection() as db:
            return {key: login for key, login in db.execute(
                "SELECT org,login FROM member WHERE username=?", (username,))
                if key in self.orgs and (self.orgs[key].visible(login) or self.admin(key, login))}

    def admin(self, key, login):
        with self.path.connection() as db:
            return bool(db.execute("SELECT 1 FROM administrator WHERE org=? AND login=?", (key, login)).fetchone())

    def administrator(self, key, login, enabled, *, actor=None):
        with self.path.connection(write=True) as db:
            if actor is not None:
                require(actor != login and db.execute(
                    "SELECT 1 FROM administrator WHERE org=? AND login=?", (key, actor)).fetchone())
            require(db.execute("SELECT 1 FROM member WHERE org=? AND login=?", (key, login)).fetchone())
            if enabled:
                db.execute("INSERT INTO administrator VALUES(?,?) ON CONFLICT DO NOTHING", (key, login))
            else:
                db.execute("DELETE FROM administrator WHERE org=? AND login=?", (key, login))

    def people(self, key):
        with self.path.connection() as db:
            return [r[0] for r in db.execute("SELECT login FROM member WHERE org=? ORDER BY login", (key,))]

    def grant(self, key, project, login, role, *, username=None, sponsor=None, expires=None, permanent=False, key_permissions=None):
        require(re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,63}", login))
        org = self.orgs[key]
        token = None
        with self.path.connection(write=True) as db:
            person = db.execute("SELECT username FROM member WHERE org=? AND login=?", (key, login)).fetchone()
            agent = db.execute("SELECT login FROM agent WHERE org=? AND login=?", (key, login)).fetchone()
            if role == "agent":
                require(not person and not username)
                if not agent:
                    token = secrets.token_hex(32)
                    db.execute("INSERT INTO agent VALUES (?,?,?)", (key, login, hashlib.sha256(token.encode()).hexdigest()))
            else:
                require(not agent and username and db.execute("SELECT 1 FROM password WHERE username=?", (username,)).fetchone())
                if person:
                    require(person[0] == username)
                else:
                    db.execute("INSERT INTO member VALUES (?,?,?)", (key, username, login))
            store = org.entries[project]
            store.path.select(db, write=True)
            store.set_access(db, "@operator", login, role, sponsor, expires, permanent=permanent)
            if key_permissions is not None:
                require(role == "agent" and token is not None)
                store.configure_key(db, sponsor, login, key_permissions)
        return token

    def revoke(self, key, project, login):
        store = self.orgs[key].entries[project]
        with store.connection(write=True) as db:
            row = db.execute("SELECT * FROM access WHERE login=?", (login,)).fetchone()
            require(row)
            store.set_access(db, "@operator", login, row["role"], row["sponsor"], row["expires"], enabled=False)

    def change_project_access(self, key, actor, project, login, role):
        require(role in ("viewer", "worker", "lead", "off") and actor != login)
        with self.path.connection(write=True) as db:
            require(db.execute("SELECT 1 FROM administrator WHERE org=? AND login=?", (key, actor)).fetchone())
            require(db.execute("SELECT 1 FROM member WHERE org=? AND login=?", (key, login)).fetchone())
            store = self.orgs[key].entries[project]
            store.path.select(db, write=True)
            row = db.execute("SELECT enabled,expires FROM access WHERE login=?", (login,)).fetchone()
            expiry = row["expires"] if row else None
            # A new grant after revocation or expiry is distinct from a role edit.
            if not row or not row["enabled"] or (expiry is not None and expiry <= time()):
                expiry = None
            store.set_access(db, actor, login, role if role != "off" else "viewer",
                             expires=expiry, enabled=role != "off")

    def offboard(self, key, actor, login):
        """Revoke one membership's authority atomically, retaining identity and history."""
        require(actor != login)
        with self.path.connection(write=True) as db:
            require(db.execute("SELECT 1 FROM administrator WHERE org=? AND login=?", (key, actor)).fetchone())
            require(db.execute("SELECT 1 FROM member WHERE org=? AND login=?", (key, login)).fetchone())
            db.execute("DELETE FROM administrator WHERE org=? AND login=?", (key, login))
            db.execute("UPDATE invitation SET active=false WHERE org=? AND issuer=?", (key, login))
            revoked, shared = set(), set()
            projects = db.execute("SELECT name FROM project WHERE org=? ORDER BY name", (key,)).fetchall()
            for (project,) in projects:
                self.path.project(key, project).select(db, write=True)
                for row in db.execute("SELECT * FROM access WHERE enabled=1 AND (login=? OR role='agent')",
                                      (login,)).fetchall():
                    if row["login"] == login or row["sponsor"] == login:
                        Workspace.set_access(db, actor, row["login"], row["role"], row["sponsor"],
                                             row["expires"], enabled=False)
                        if row["role"] == "agent":
                            revoked.add(row["login"])
                    else:
                        shared.add(row["login"])
            self.path.select(db)
            for agent in revoked - shared:
                db.execute("UPDATE agent SET digest=? WHERE org=? AND login=?",
                           (secrets.token_hex(32), key, agent))
