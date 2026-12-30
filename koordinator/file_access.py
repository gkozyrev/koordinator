"""Resolve file audiences live, including versioned memory dependencies."""
import json

from koordinator.authorization import require
from koordinator.memory.access import Access
from koordinator.workspace import rights


def authorize(db, user):
    require("files" in rights(db, user))


def personal(user):
    return "personal:" + user


def origins(db, user, *, write=False):
    authorize(db, user)
    options = {personal(user): ("Personal", []), "project": ("Project", [])}
    # Search only needs audiences that actually have files. The upload picker
    # additionally includes writable targets that have no files yet.
    linked = [] if write else [row[0] for row in db.execute("SELECT DISTINCT origin FROM drive_version")]
    for task, details in db.execute("SELECT id,details FROM task WHERE ? OR 'task:' || id=ANY(?)", (write, linked)):
        options["task:" + task] = (task, json.loads(details).get("areas", []))
    for key, title, kind, version in db.execute(
            "SELECT id,title,kind,version FROM document WHERE ? OR 'document:' || id::text=ANY(?)", (write, linked)):
        options[f"document:{key}"] = (f"{title} · v{version}", [kind])
    access = Access(db, user)
    ids = [s.split(":")[1] for s in linked if s.startswith(("context:", "record:", "result:"))]
    for row in db.execute("""SELECT * FROM memory_resource WHERE kind IN ('context','record','result')
                          AND (? OR id=ANY(?)) ORDER BY created DESC,id""", (write, ids)):
        item = dict(row)
        key = item["id"]
        access.resources[key] = item
        if not access.decision(key, "write" if write else "read"):
            continue
        prefix = item["kind"] + ":" + key
        if item["kind"] == "context":
            options[prefix] = (item["title"], item["labels"])
            continue
        versions = db.execute("""SELECT v.version,v.labels FROM memory_version v
            JOIN memory_stream s ON s.resource=v.resource WHERE v.resource=?
            AND (v.version=s.latest OR (NOT ? AND EXISTS (
                SELECT 1 FROM drive_version WHERE origin=? || ':' || v.version::text)))""",
            (key, write, prefix))
        for version, labels in versions:
            if access.version_allowed(key, version):
                parent = access.resource(item["parent"])
                options[f"{prefix}:{version}"] = (item["title"], sorted(set(labels + parent["labels"])))
    return options


def check(db, user, origin, *, write=False):
    authorize(db, user)
    require(isinstance(origin, str) and "\0" not in origin)
    if origin in (personal(user), "project"):
        return
    kind, _, key = origin.partition(":")
    if kind == "task":
        require(db.execute("SELECT 1 FROM task WHERE id=?", (key,)).fetchone())
    elif kind == "document":
        require(db.execute("SELECT 1 FROM document WHERE id::text=?", (key,)).fetchone())
    elif kind in ("context", "record", "result"):
        key, _, version = key.partition(":")
        access = Access(db, user)
        item = access.get(key, "write" if write else "read")
        require(item["kind"] == kind)
        if kind == "context":
            require(origin == "context:" + key)
        else:
            require(version.isascii() and version.isdecimal() and len(version) <= 19)
            require(int(version) <= 2**63 - 1 and version == str(int(version)) and access.version_allowed(key, int(version)))
            if write:
                require(db.execute("SELECT 1 FROM memory_stream WHERE resource=? AND latest=?",
                                   (key, int(version))).fetchone())
    else:
        require(False)
