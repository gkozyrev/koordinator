import asyncio
import hashlib
import hmac
import secrets
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from starlette.concurrency import run_in_threadpool

from koordinator.i18n import tr
from koordinator.postgres import Scope


def password_digest(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**16, r=8, p=1, maxmem=96 * 1024 * 1024)


class WebPasswords:
    def __init__(self, path: Path | Scope):
        self.path = path
        self.hash_workers = asyncio.Semaphore(2)
        with self.connection(write=True) as db:
            if not isinstance(path, Scope):
                db.execute("""
                    CREATE TABLE IF NOT EXISTS password (
                        username TEXT PRIMARY KEY,
                        salt BLOB NOT NULL,
                        digest BLOB NOT NULL,
                        version INTEGER NOT NULL DEFAULT 1
                    )
                """)
                db.execute("CREATE TABLE IF NOT EXISTS session_key (id INTEGER PRIMARY KEY, secret TEXT NOT NULL)")
            db.execute("INSERT INTO session_key (id, secret) VALUES (1, ?) ON CONFLICT DO NOTHING", (secrets.token_hex(32),))
            self.session_key = db.execute("SELECT secret FROM session_key WHERE id = 1").fetchone()[0]

    @contextmanager
    def connection(self, *, write=False):
        if isinstance(self.path, Scope):
            with self.path.connection(write=write) as db:
                yield db
        else:
            with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
                yield db

    def get(self, user):
        with self.connection() as db:
            return db.execute("SELECT salt, digest, version FROM password WHERE username = ?", (user,)).fetchone()

    def version(self, user):
        record = self.get(user)
        return record[2] if record else None

    async def authenticate(self, user, password):
        if not isinstance(user, str) or not isinstance(password, str) or not 1 <= len(password) <= 256:
            return None
        record = self.get(user)
        salt, digest, version = record or (bytes(16), bytes(64), None)
        async with self.hash_workers:
            computed = await run_in_threadpool(password_digest, password, salt)
        return version if hmac.compare_digest(digest, computed) else None

    async def change(self, user, password, previous_version):
        async with self.hash_workers:
            return await run_in_threadpool(self.save, user, password, previous_version)

    def save(self, user, password, previous_version=None):
        if not isinstance(password, str) or not 12 <= len(password) <= 256:
            raise ValueError(tr('Passwords must contain 12 to 256 characters.'))
        salt = secrets.token_bytes(16)
        digest = password_digest(password, salt)
        with self.connection(write=True) as db:
            if previous_version is None:
                record = db.execute(
                    "INSERT INTO password (username, salt, digest) VALUES (?, ?, ?) ON CONFLICT DO NOTHING",
                    (user, salt, digest),
                )
                version = 1
            else:
                record = db.execute(
                    """UPDATE password SET salt = ?, digest = ?, version = version + 1
                       WHERE username = ? AND version = ?""",
                    (salt, digest, user, previous_version),
                )
                version = previous_version + 1
            if record.rowcount != 1:
                raise ValueError(tr('The password was already set or changed in another session.'))
        return version


def main():
    import argparse
    import os
    import sys

    parser = argparse.ArgumentParser(description="Provision a web password received via stdin.")
    parser.add_argument("db", type=Path)
    parser.add_argument("username")
    args = parser.parse_args()
    os.umask(0o077)
    WebPasswords(args.db).save(args.username, sys.stdin.readline().rstrip("\r\n"))


if __name__ == "__main__":
    main()
