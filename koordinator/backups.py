"""Install-scoped PostgreSQL snapshots and matching immutable local Drive objects."""
import logging
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import anyio
import psycopg

from koordinator.storage import Storage
from koordinator.workspace import require


def destination(scope):
    default = Path(os.getenv("KOORDINATOR_STORAGE") or scope.root / "storage") / ".backups"
    return Path(os.getenv("KOORDINATOR_BACKUPS") or default) / scope.name


def snapshot(scope):
    root = destination(scope)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    name = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid4().hex[:12]
    with tempfile.TemporaryDirectory(dir=root) as tmp, scope.connection() as db:
        work = Path(tmp)
        projects = [scope.project(*row) for row in db.execute("SELECT org,name FROM project")]
        snapshot_id = db.execute("SELECT pg_export_snapshot()").fetchone()[0]
        archive = work / "database.dump"
        env = os.environ.copy()
        # Only pass explicit options. The bundled libpq may be newer than pg_dump.
        options = psycopg.conninfo.conninfo_to_dict(os.environ["KOORDINATOR_DSN"])
        options.pop("password", None)
        env["PGPASSWORD"] = db.conn.info.password
        args = ["pg_dump", "--no-password", "--format=custom", "--file", str(archive),
                "--snapshot", snapshot_id, "--dbname", psycopg.conninfo.make_conninfo(**options)]
        for schema in [scope, *projects]:
            args.extend(["--schema", schema.name])
        subprocess.run(args, check=True, env=env, stderr=subprocess.DEVNULL)
        subprocess.run(["pg_restore", "--file", os.devnull, str(archive)], check=True,
                       stderr=subprocess.DEVNULL)
        size = archive.stat().st_size
        for project in projects:
            project.select(db)
            storage = Storage(project, "local")
            for key, expected in db.execute("SELECT object_key,size FROM drive_version WHERE backend='local'"):
                storage.check(key)
                source = storage.root / key
                if source.is_symlink() or source.stat().st_size != expected:
                    raise OSError("Drive object mismatch")
                target = work / "storage" / key
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
                if target.stat().st_size != expected:
                    raise OSError("Incomplete copy")
                size += expected
        work.rename(root / name)
        return name, size


def configure(scope, actor, action):
    with scope.connection(write=True) as db:
        require(db.execute("SELECT 1 FROM server_administrator WHERE username=?", (actor,)).fetchone())
        if action == "run":
            db.execute("UPDATE backup_state SET requested=true")
        else:
            require(action in ("daily", "pause"))
            db.execute("UPDATE backup_state SET daily=?", (action == "daily",))


def tick(scope):
    # A session lock excludes another worker without holding the catalog write lock during pg_dump.
    with scope.connection() as lock:
        if not lock.execute("SELECT pg_try_advisory_lock(hashtextextended(?,1))", (scope.name,)).fetchone()[0]:
            return
        due = lock.execute("""SELECT 1 FROM backup_state WHERE requested OR
            (daily AND (succeeded IS NULL OR succeeded < now()-interval '1 day')
             AND (attempted IS NULL OR attempted < now()-interval '1 hour'))""").fetchone()
        if not due:
            return
        with scope.connection(write=True) as db:
            db.execute("UPDATE backup_state SET attempted=now(), requested=false, failure=NULL")
        try:
            name, size = snapshot(scope)
        except Exception as exc:
            with scope.connection(write=True) as db:
                db.execute("UPDATE backup_state SET failure=?", (type(exc).__name__,))
            logging.getLogger(__name__).error("Backup failed (%s)", type(exc).__name__)
        else:
            with scope.connection(write=True) as db:
                db.execute("UPDATE backup_state SET succeeded=now(),archive=?,bytes=?,failure=NULL", (name, size))


async def worker(directory):
    while True:
        try:
            await anyio.to_thread.run_sync(tick, directory.path)
        except psycopg.Error:
            logging.getLogger(__name__).warning("Could not check the backup schedule")
        await anyio.sleep(30)
