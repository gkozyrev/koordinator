"""Offline checks for a project snapshot. Never writes to the input database."""
import hashlib
import secrets
import sqlite3
import struct
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from koordinator.store import Store
from koordinator.workspace import Workspace, require


def manifest(db):
    require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "Integrity check failed")
    require(not db.execute("PRAGMA foreign_key_check").fetchall(), "Orphan records")
    result = {}
    for table, order in (("task", "id"), ("question", "id"), ("task_attachment", "task_id,id")):
        digest = hashlib.sha256()
        count = 0
        for row in db.execute(f"SELECT * FROM {table} ORDER BY {order}"):
            count += 1
            for value in row:
                raw = value if isinstance(value, bytes) else str(value).encode()
                digest.update(type(value).__name__.encode() + struct.pack(">Q", len(raw)) + raw)
        result[table] = (count, digest.hexdigest())
    return result


def snapshot(source, destination):
    require(not destination.exists(), "Destination must be new")
    source = source.resolve(strict=True)
    require(not any(Path(str(source)+suffix).exists() for suffix in ("-wal", "-journal")),
            "Use a checkpointed offline snapshot without journals")
    with closing(sqlite3.connect(source.as_uri()+"?mode=ro&immutable=1", uri=True)) as db:
        db.execute("BEGIN")
        require(not db.execute("SELECT 1 FROM sqlite_master WHERE name='binding'").fetchone(),
                "Cannot import a managed project")
        before = manifest(db)
        with destination.open("xb"):
            pass
        with closing(sqlite3.connect(destination)) as copy:
            db.backup(copy)
    candidate = Workspace(destination)
    with closing(sqlite3.connect(destination)) as db:
        require(before == manifest(db), "Unexpected changes to legacy data")
    return candidate, before


def rehearse(source):
    with TemporaryDirectory() as folder:
        path = Path(folder) / "copy.sqlite3"
        new, before = snapshot(source, path)
        actor = "probe-" + secrets.token_hex(8)
        new.grant("@operator", actor, "worker")
        current = new.bind(actor)
        current.claim(actor, actor, dict(summary="probe", areas=[], merge_requests=[], blocker=None))
        file = current.add_attachment(actor, actor, "probe.txt", "text/plain", b"proof")
        prior = Store(path)
        require(prior.attachment(actor, file["id"])["content"] == b"proof")
        prior.update(actor, actor, 2, {"summary": "rollback"}, None)
        task = Workspace(path).bind(actor).snapshot(actor, actor)["tasks"][0]
        require(task["revision"] == 3 and task["summary"] == "rollback")
        return before
