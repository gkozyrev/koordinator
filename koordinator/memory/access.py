"""One project snapshot per operation. All lookups, including lists, use the same decision."""
from secrets import token_hex

from psycopg.types.json import Jsonb

from koordinator.authorization import require, resolve


class Access:
    def __init__(self, db, login):
        self.db = db
        self.actor = resolve(db, login)
        require("read" in self.actor.permissions)
        self.person = self.actor.person
        self.policy = dict(db.execute("SELECT * FROM memory_policy").fetchone())
        self.groups = {k for k, members in self.policy["teams"].items() if self.person in members}
        self.grants = dict(db.execute("SELECT scope,actions FROM memory_grant WHERE agent=? AND sponsor=?",
                                      (login, self.person))) if self.actor.agent else {}
        self.ready = None
        self.resources = {}
        self.decisions = {}

    def delegated(self, action, scope="*"):
        return (not self.actor.agent or action in self.grants.get("*", ())
                or action in self.grants.get(scope, ()))

    def admin(self, area=None):
        if not self.delegated("manage"):
            return False
        permissions = resolve(self.db, self.person).permissions
        if "manage" in permissions:
            return True
        if not area or "write" not in permissions:
            return False
        row = self.db.execute("SELECT sponsor FROM memory_manager WHERE login=? AND ?=ANY(areas)",
                              (self.person, area)).fetchone()
        return bool(row and "manage" in resolve(self.db, row[0]).permissions)

    def resource(self, key):
        if key not in self.resources:
            row = self.db.execute("SELECT * FROM memory_resource WHERE id=?", (key,)).fetchone()
            self.resources[key] = dict(row) if row else None
        return self.resources[key]

    def audience(self, item):
        if item["owner"] == self.person:
            return "owner"
        if item["visibility"] == "restricted":
            if self.person in item["people"]:
                return "member"
            if self.groups.intersection(item["teams"]):
                return "team"
        # Organization visibility is still bounded by access to the containing project.
        if item["visibility"] in {"inherited", "organization"}:
            return item["visibility"]
        return None

    def allowed(self, item, action, reason):
        # Allow lists narrow the base audience. A semantic label alone never grants access.
        allow_lists = []
        for rule in self.policy["rules"]:
            if rule["action"] != action or self.person in rule["exceptions"]:
                continue
            if rule["category"] and rule["category"] not in item["labels"]:
                continue
            if rule["context"] and rule["context"] not in (item["id"], item["parent"]):
                continue
            match = (rule["relationship"] in ("any", reason)
                     and (not (rule["people"] or rule["teams"]) or self.person in rule["people"]
                          or bool(self.groups.intersection(rule["teams"]))))
            if rule["effect"] == "deny" and match:
                return False
            if rule["effect"] == "allow":
                allow_lists.append(match)
        return all(allow_lists)

    def dependencies(self, key):
        return self.db.execute("""SELECT d.original,d.original_version,d.released,src.latest
                FROM memory_dependency d JOIN memory_stream result ON result.resource=d.result
                JOIN memory_stream src ON src.resource=d.original
                WHERE d.result=? AND d.version=result.latest""", (key,))

    def version_allowed(self, key, version):
        if not self.decision(key):
            return False
        row = self.db.execute("""SELECT v.labels,v.state,v.conflict,s.latest FROM memory_version v
                  JOIN memory_stream s ON s.resource=v.resource WHERE v.resource=? AND v.version=?""",
                              (key, version)).fetchone()
        if not row:
            return False
        if row["latest"] == version:
            return True
        item = self.resource(key)
        # External grants cover only the current upstream snapshot.
        if self.resource(item["parent"])["kind"] == "source":
            return False
        if item["owner"] != self.person and (row["state"] != "ready" or row["conflict"] or
                any(self.policy["categories"].get(t, {}).get("protected") for t in row["labels"])):
            return False
        if not self.allowed(item | {"labels": row["labels"]}, "read", self.audience(item)):
            return False
        if item["kind"] == "result":
            for original, old_version in self.db.execute("""SELECT original,original_version FROM memory_dependency
                    WHERE result=? AND version=? AND NOT released""", (key, version)):
                if not self.version_allowed(original, old_version):
                    return False
        return True

    def decision(self, key, action="read"):
        cached = (key, action)
        if cached in self.decisions:
            return self.decisions[cached]
        self.decisions[cached] = None  # cycles deny
        item = self.resource(key)
        if not item or (action != "read" and "write" not in self.actor.permissions):
            return None
        parent = item["parent"]
        if not self.delegated(action, parent or key):
            return None
        if parent and not self.decision(parent):
            return None
        if action != "read" and not self.decision(key):
            return None
        if action == "share" and item["owner"] != self.person:
            return None
        if item["kind"] == "result":
            for dep in self.dependencies(key):
                if not dep["released"] and not self.version_allowed(dep["original"], dep["original_version"]):
                    return None
        if item["kind"] == "record" and parent and self.resource(parent)["kind"] == "source":
            valid = self.db.execute("""SELECT 1 FROM memory_origin o JOIN memory_source s ON o.source=s.resource
                     WHERE o.resource=? AND s.enabled AND s.status='ok' AND o.valid_until>clock_timestamp()
                     AND NOT o.withdrawn AND ?=ANY(o.readers)""", (key, self.person)).fetchone()
            if not valid:
                return None
        if item["kind"] in {"record", "result"} and item["owner"] != self.person:
            if any(self.policy["categories"].get(tag, {}).get("protected") for tag in item["labels"]):
                return None
            if self.ready is None:
                self.ready = {r[0] for r in self.db.execute("""SELECT s.resource FROM memory_stream s
                    JOIN memory_version v ON s.resource=v.resource AND s.latest=v.version
                    WHERE v.state='ready' AND NOT v.conflict""")}
            if key not in self.ready:
                return None
        reason = self.audience(item)
        if not reason or not self.allowed(item, action, reason):
            return None
        self.decisions[cached] = reason
        return reason

    def get(self, key, action="read"):
        require(self.decision(key, action))
        return self.resource(key)

    def visible(self, kind):
        for row in self.db.execute("SELECT * FROM memory_resource WHERE kind=? ORDER BY created DESC,id", (kind,)):
            self.resources[row["id"]] = dict(row)
            if self.decision(row["id"]):
                yield self.resources[row["id"]]

    def create(self, kind, title, *, parent=None, visibility="private"):
        require("write" in self.actor.permissions and title.strip())
        if parent:
            self.get(parent, "write")
        else:
            require(self.delegated("write"))
        key = token_hex(16)
        self.db.execute("""INSERT INTO memory_resource(id,kind,title,owner,parent,visibility)
                           VALUES(?,?,?,?,?,?)""", (key, kind, title.strip(), self.person, parent, visibility))
        self.audit("create", key)
        return key

    def audit(self, operation, key=None, **details):
        self.db.execute("""INSERT INTO memory_audit(actor,sponsor,operation,resource,revision,details)
                           VALUES(?,?,?,?,?,?)""", (self.actor.login, self.person, operation, key,
                                                    self.policy["revision"], Jsonb(details)))
