"""Upgrade an occupied v0.1.0 schema, including an interrupted attempt."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from koordinator.directory import Directory
from koordinator.sqlite_import import import_workspace
from tests.pg_case import PostgresCase
from tests.test_postgres import ORG, synthetic_snapshot


class ReleaseUpgrade(PostgresCase):
    def test_upgrade_is_atomic_and_repeatable(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        target = root / "target"
        old = synthetic_snapshot(root).bind("lead")
        glob = Path.glob

        def previous(path, pattern):
            files = sorted(glob(path, pattern))
            return files[:2] if path.name == "migrations" else files

        with patch.object(Path, "glob", previous):
            import_workspace(root, target)
            catalog = Directory(target).path

        read = Path.read_text

        def broken(path, **kwargs):
            script = read(path, **kwargs)
            if path.name == "project_003.sql":
                return script + "\nSELECT 1/0;"
            return script

        from psycopg.errors import DivisionByZero
        with patch.object(Path, "read_text", broken), self.assertRaises(DivisionByZero):
            Directory(target)
        with catalog.connection() as db:
            self.assertEqual(db.execute("SELECT max(version) FROM migration").fetchone(), (2,))
            self.assertIsNone(db.execute("SELECT to_regclass('invitation')").fetchone()[0])
            catalog.project(ORG, "pilot").select(db, write=False)
            self.assertIsNone(db.execute("SELECT to_regclass('team_delegate')").fetchone()[0])

        for _ in range(2):
            directory = Directory(target)
            self.assertTrue(directory.admin(ORG, "lead"))
            self.assertEqual(asyncio.run(directory.accounts.authenticate("user", "synthetic-password")), 1)
            org = directory.orgs[ORG]
            self.assertEqual(asyncio.run(org.verify_token("test")).client_id, "robot")
            user = org.entries["pilot"].bind("lead")
            self.assertEqual(user.overview(), old.overview())
            self.assertEqual(user.decisions(), old.decisions())
            file = user.snapshot("lead", "one")["tasks"][0]["attachments"][0]
            self.assertEqual(user.attachment("one", file["id"])["content"], b"proof")
