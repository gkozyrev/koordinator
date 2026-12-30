"""PostgreSQL namespaces, transactional migrations and shared Store query interface."""
import os
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path

import psycopg
from psycopg import sql


def rows(cursor):
    names = [column.name for column in cursor.description or ()]

    class Row(tuple):
        def keys(self):
            return names

        def __getitem__(self, key):
            return super().__getitem__(names.index(key) if isinstance(key, str) else key)

    return Row


class Transaction:
    def __init__(self, conn):
        self.conn = conn
        self.total_changes = 0

    def execute(self, query, params=()):
        # Shared Store statements use qmark parameters, never literal question marks.
        cursor = self.conn.execute(query.replace("?", "%s"), params or None)
        if cursor.statusmessage.startswith(("INSERT", "UPDATE", "DELETE")):
            self.total_changes += cursor.rowcount
        return cursor


class Scope:
    def __init__(self, *parts):
        self.root = Path(parts[0])
        self.name = "ko_" + sha256("\0".join(parts).encode()).hexdigest()[:48]

    def project(self, org, project):
        scope = Scope(self.name, org, project)
        scope.catalog, scope.org = self, org
        return scope

    def select(self, db, *, write=False):
        if write:
            # Serialize read/check/write sequences only within this scope.
            db.execute("SELECT pg_advisory_xact_lock(hashtextextended(?,0))", (self.name,))
        db.conn.execute(sql.SQL("SET LOCAL search_path TO {}, pg_temp").format(sql.Identifier(self.name)))

    @contextmanager
    def connection(self, *, write=False):
        dsn = os.getenv("KOORDINATOR_DSN")
        if not dsn:
            raise RuntimeError("Set KOORDINATOR_DSN for PostgreSQL (see docs/LOCAL.md)")
        options = {}
        if (secret := os.getenv("KOORDINATOR_PASSWORD_FILE")) and not os.getenv("PGPASSWORD"):
            options["password"] = Path(secret).read_text().strip()
        with psycopg.connect(dsn, row_factory=rows, **options) as conn:
            if write:
                conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            else:
                conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            db = Transaction(conn)
            db.scope = self
            self.select(db, write=write)
            yield db

    def migrate(self, db, kind, *, fresh=False, existing=False):
        self.select(db, write=True)
        exists = db.execute("SELECT 1 FROM pg_namespace WHERE nspname=?", (self.name,)).fetchone()
        if fresh and exists:
            raise ValueError("Target namespace already exists")
        if not exists:
            if existing:
                raise ValueError("Missing project schema")
            db.conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(self.name)))
            db.execute("CREATE TABLE migration(version integer PRIMARY KEY, checksum text NOT NULL)")
        applied = dict(db.execute("SELECT version,checksum FROM migration"))
        files = sorted(Path(__file__).with_name("migrations").glob(f"{kind}_*.sql"))
        if not files or sorted(applied) != list(range(1, len(applied)+1)) or len(applied) > len(files):
            raise ValueError("Unsupported database version")
        for version, path in enumerate(files, 1):
            script = path.read_text(encoding="utf-8")
            checksum = sha256(script.encode()).hexdigest()
            if path.stem != f"{kind}_{version:03}" or applied.get(version, checksum) != checksum:
                raise ValueError(f"Invalid migration {path.name}")
            if version not in applied:
                db.conn.execute(script)
                db.execute("INSERT INTO migration VALUES(?,?)", (version, checksum))
