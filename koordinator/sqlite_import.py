"""Transactional import from trusted, offline, checkpointed SQLite copies."""
import hashlib
import json
import re
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from koordinator.postgres import Scope
from koordinator.projects import SLUG
from koordinator.rehearsal import snapshot
from koordinator.workspace import ROLES, require

PROJECT = ("task", "task_attachment", "question", "access", "event", "document", "finding", "origin_finding", "run")
IDENTITIES = {"event": "seq", "document": "id", "finding": "id", "question": "id"}


@contextmanager
def offline(path, tables):
    path = path.resolve(strict=True)
    require(not any(Path(str(path)+suffix).exists() for suffix in ("-wal", "-journal")),
            "Use a checkpointed offline snapshot without journals")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1", uri=True)) as src:
        src.execute("PRAGMA trusted_schema=OFF")
        require(src.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity failure")
        require(not src.execute("PRAGMA foreign_key_check").fetchall(), "Orphan records")
        actual = {name for name, in src.execute("SELECT name FROM sqlite_master WHERE type='table'")
                  if not name.startswith("sqlite_")}
        require(actual == set(tables), "Unexpected SQLite tables")
        yield src


def transfer(src, db, table, org=None):
    # Identifiers come only from the fixed table list and the target migrations.
    # Legacy keys retain their original read/write scope after import.
    columns = [c.name for c in db.execute(f"SELECT * FROM {table} LIMIT 0").description
               if c.name not in ("position", "drive_id", "agent_permissions")]
    source = columns if org is None else columns[1:]
    require(set(source) == {r[1] for r in src.execute(f"PRAGMA table_info({table})")},
            f"Unsupported columns in {table}")
    fields = ",".join(columns)
    marks = ",".join("?" for _ in columns)
    count = 0
    for row in src.execute(f"SELECT {','.join(source)} FROM {table} ORDER BY rowid"):
        if table == "task_attachment":
            _, identifier, name, media, size, content = row
            metadata = json.dumps([name, media]).encode()
            require(len(content) == size and hashlib.sha256(metadata+b"\0"+content).hexdigest() == identifier,
                    "Attachment checksum mismatch")
        if table == "task":
            require(isinstance(json.loads(row[2]), dict), "Invalid task details")
        values = row if org is None else (org, *row)
        saved = db.execute(f"INSERT INTO {table}({fields}) VALUES({marks}) RETURNING {fields}", values)
        require(saved.fetchone() == values, f"Value mismatch in {table}")
        count += 1
    where = "" if org is None else " WHERE org=?"
    require(db.execute(f"SELECT count(*) FROM {table}{where}", () if org is None else (org,)).fetchone()[0] == count,
            f"Count mismatch in {table}")
    if table in IDENTITIES:
        col = IDENTITIES[table]
        db.execute(f"SELECT setval(pg_get_serial_sequence('{table}','{col}'),"
                   f" greatest(coalesce(max({col}),0)+1,1),false) FROM {table}")
    return count


def legacy_project(source, db):
    with TemporaryDirectory() as folder:
        path = Path(folder) / "copy.sqlite3"
        _, before = snapshot(source, path)
        with closing(sqlite3.connect(path)) as src:
            for table in PROJECT:
                transfer(src, db, table)
        db.execute("UPDATE access SET enabled=0")
        return before


def import_workspace(source, root):
    catalog = Scope(str(root.resolve()))
    counts = {}
    with catalog.connection(write=True) as db:
        catalog.migrate(db, "catalog", fresh=True)
        for file, tables in (("identity", ("password", "session_key")),
                             ("directory", ("org", "member", "administrator", "project"))):
            with offline(source / f"{file}.sqlite3", tables) as src:
                for table in tables:
                    counts[table] = transfer(src, db, table)
        require(db.execute("SELECT id FROM session_key").fetchall() == [(1,)], "Invalid session key")
        projects = db.execute("SELECT org,name FROM project").fetchall()
        orgs = {key for key, in db.execute("SELECT key FROM org")}
        expected = {Path("identity.sqlite3"), Path("directory.sqlite3")}
        for key in orgs:
            require(re.fullmatch("[0-9a-f]{32}", key), "Invalid organization key")
            file = Path(key) / "agents.sqlite3"
            expected.add(file)
            with offline(source / file, ("agent",)) as src:
                counts[key] = transfer(src, db, "agent", key)
        require(not db.execute("SELECT 1 FROM agent JOIN member USING(org,login)").fetchone(),
                "Agent and person share a login")
        agents = set(db.execute("SELECT org,login FROM agent"))
        people = set(db.execute("SELECT org,login FROM member"))
        for key, name in projects:
            require(re.fullmatch(SLUG, name), "Invalid project")
            file = Path(key) / f"project-{name}.sqlite3"
            expected.add(file)
            with offline(source / file, (*PROJECT, "binding")) as src:
                require(src.execute("SELECT * FROM binding").fetchall() == [(key, name)], "Wrong project binding")
                for login, role in src.execute("SELECT login,role FROM access WHERE enabled=1"):
                    identities = agents if role == "agent" else people
                    require(role in ROLES and (key, login) in identities, "Unbound project role")
                catalog.project(key, name).migrate(db, "project", fresh=True)
                counts[f"{key}/{name}"] = {t: transfer(src, db, t) for t in (*PROJECT, "binding")}
        require(expected == {p.relative_to(source) for p in source.rglob("*.sqlite3")},
                "Unexpected SQLite files in snapshot")
    return counts
