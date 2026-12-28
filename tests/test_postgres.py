import asyncio
import hashlib
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

from koordinator.accounts import WebPasswords
from koordinator.directory import Directory
from koordinator.sqlite_import import import_workspace
from koordinator.workspace import CoordinationError, Workspace
from tests.pg_case import PostgresCase

ORG = "a" * 32
DETAILS = dict(summary="work", areas=[], merge_requests=[], blocker=None,
               checklist=[{"text": "test", "done": False}])


def synthetic_snapshot(root):
    accounts = WebPasswords(root / "identity.sqlite3")
    accounts.save("user", "synthetic-password")
    with closing(sqlite3.connect(root / "directory.sqlite3")) as db, db:
        db.executescript("""
            CREATE TABLE org(key TEXT, title TEXT);
            CREATE TABLE member(org TEXT, username TEXT, login TEXT);
            CREATE TABLE administrator(org TEXT, login TEXT);
            CREATE TABLE project(org TEXT, name TEXT);
        """)
        db.execute("INSERT INTO org VALUES (?, 'Studio')", (ORG,))
        db.execute("INSERT INTO member VALUES (?, 'user', 'lead')", (ORG,))
        db.execute("INSERT INTO administrator VALUES (?, 'lead')", (ORG,))
        db.execute("INSERT INTO project VALUES (?, 'pilot')", (ORG,))
    folder = root / ORG
    folder.mkdir()
    with closing(sqlite3.connect(folder / "agents.sqlite3")) as db, db:
        db.execute("CREATE TABLE agent(login TEXT, digest TEXT)")
        db.execute("INSERT INTO agent VALUES ('robot', ?)", (hashlib.sha256(b"test").hexdigest(),))
    store = Workspace(folder / "project-pilot.sqlite3")
    with store.connection(write=True) as db:
        db.execute("CREATE TABLE binding(org TEXT, project TEXT)")
        db.execute("INSERT INTO binding VALUES (?, 'pilot')", (ORG,))
    store.grant("@operator", "lead", "lead")
    store.grant("@operator", "robot", "agent", "lead", time.time()+3600)
    user = store.bind("lead")
    user.claim("lead", "one", DETAILS)
    user.add_attachment("lead", "one", "test", "text/plain", b"proof")
    user.ask("lead", "one", None, "api", "question", recipient="robot")
    user.respond("lead", 1, "close", "decision")
    user.apply("report", "one", "issue")
    user.apply("process", "Review", "Draft", ref=1)
    user.apply("publish", "1")
    user.apply("start", "one", ref=1)
    return store


class MigrationTests(PostgresCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.target = self.root / "target"

    def test_import_restart_and_sequences(self):
        old = synthetic_snapshot(self.root).bind("lead")
        def hashes():
            return {p: hashlib.sha256(p.read_bytes()).digest() for p in self.root.rglob("*") if p.is_file()}
        before = hashes()
        report = import_workspace(self.root, self.target)
        self.assertEqual(report[f"{ORG}/pilot"]["task_attachment"], 1)
        with self.assertRaises(ValueError):
            import_workspace(self.root, self.target)
        self.assertEqual(before, hashes())
        directory = Directory(self.target)
        self.assertTrue(directory.admin(ORG, "lead"))
        self.assertEqual(directory.memberships("user"), {ORG: "lead"})
        self.assertEqual(asyncio.run(directory.accounts.authenticate("user", "synthetic-password")), 1)
        org = directory.orgs[ORG]
        self.assertEqual(asyncio.run(org.verify_token("test")).client_id, "robot")
        user = org.entries["pilot"].bind("lead")
        self.assertEqual(user.overview(), old.overview())
        self.assertEqual(user.decisions(), old.decisions())
        file = user.snapshot("lead", "one")["tasks"][0]["attachments"][0]
        self.assertEqual(user.attachment("one", file["id"])["content"], b"proof")
        self.assertEqual(user.apply("process", "Review", "Next", version=1)["result"], 2)
        self.assertEqual(user.apply("report", "one", "next")["result"], 2)
        self.assertEqual(user.ask("lead", "one", None, "api", "again", recipient="robot")["question"]["id"], 2)
        user.set_checklist_item("lead", "one", 2, 0, True)
        again = Directory(self.target).orgs[ORG].entries["pilot"].bind("lead")
        self.assertTrue(again.snapshot("lead", "one")["tasks"][0]["checklist"][0]["done"])

    def test_failed_import_rolls_back_whole_namespace(self):
        store = synthetic_snapshot(self.root)
        with store.connection(write=True) as db:
            db.execute("UPDATE task_attachment SET content=?", (b"wrong",))
        with self.assertRaisesRegex(CoordinationError, "checksum"):
            import_workspace(self.root, self.target)
        with store.connection(write=True) as db:
            db.execute("UPDATE task_attachment SET content=?", (b"proof",))
        import_workspace(self.root, self.target)

    def test_concurrent_revision_and_question(self):
        directory = Directory(self.target)
        store = directory.project(directory.create("Studio"), "pilot")
        for login in ("worker", "other"):
            store.grant("@operator", login, "worker")
        user = store.bind("worker")
        user.claim("worker", "one", DETAILS)
        gate = Barrier(6, timeout=15)

        def compete(index):
            gate.wait()
            try:
                user.update("worker", "one", 1, {"summary": str(index)}, None)
                won = True
            except CoordinationError:
                won = False
            asked = user.ask("worker", "one", None, "api", "Question", recipient="other")
            return won, asked["created"]

        with ThreadPoolExecutor(6) as pool:
            wins, questions = zip(*pool.map(compete, range(6)))
        self.assertEqual((sum(wins), sum(questions)), (1, 1))
        actions = [e["action"] for e in user.overview()["events"]]
        self.assertEqual((actions.count("update"), actions.count("ask")), (1, 1))
