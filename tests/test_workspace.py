import sqlite3
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path

import psycopg
from starlette.testclient import TestClient

from koordinator.directory import Directory
from koordinator.portal import portal
from koordinator.rehearsal import manifest, rehearse
from koordinator.store import CoordinationError, Store
from tests.pg_case import PostgresCase

DETAILS = dict(summary="work", areas=["api"], merge_requests=[], blocker=None)


class Teams(PostgresCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.directory = d = Directory(self.root)
        self.a, self.b = d.create("Alpha"), d.create("Beta")
        self.db = d.project(self.a, "pilot")
        self.other = d.project(self.b, "pilot")
        self.db.grant("@operator", "lead", "lead")
        self.db.grant("@operator", "worker", "worker")
        self.db.grant("@operator", "viewer", "viewer")
        self.worker = self.db.bind("worker")
        self.lead = self.db.bind("lead")
        self.worker.claim("worker", "one", DETAILS)

    def test_publish_from_editor_is_atomic_and_requires_manage(self):
        with self.assertRaises(CoordinationError):
            self.worker.apply("knowledge", "Welcome", "Draft", publish=True)
        self.assertFalse(self.lead.overview()["documents"])
        self.lead.apply("knowledge", "Welcome", "Ready", publish=True)
        self.assertEqual(self.lead.overview()["documents"][0]["approved_by"], "lead")

    def test_inbox_follows_the_next_participant(self):
        viewer = self.db.bind("viewer")
        question = self.worker.ask("worker", "one", None, "api", "ok?", recipient="lead")["question"]
        self.assertEqual(self.lead.inbox()["questions"], [question])
        self.assertEqual(self.worker.inbox()["questions"], [])
        self.assertEqual(viewer.inbox()["questions"], [])
        self.lead.respond("lead", question["id"], "reply", "ok")
        self.assertEqual(self.lead.inbox()["questions"], [])
        self.assertEqual(self.worker.inbox()["questions"][0]["reply"], "ok")
        self.worker.respond("worker", question["id"], "close", "agreed")
        self.assertEqual(self.worker.inbox()["questions"], [])
        self.lead.apply("process", "Review", "Draft")
        self.lead.apply("publish", "1")
        self.lead.apply("start", "one", ref=1)
        self.worker.apply("submit", "one", "proof", 1)
        self.assertEqual(self.lead.inbox()["reviews"][0]["evidence"], "proof")
        self.assertEqual(self.worker.inbox()["reviews"], [])
        self.assertEqual(viewer.inbox()["reviews"], [])
        self.lead.apply("approve", "one", "ok", 2)
        self.assertEqual(self.lead.inbox()["reviews"], [])

    def test_decisions(self):
        self.lead.apply("process", "Review", "Draft\nRelease")
        self.lead.apply("publish", "1")
        self.lead.apply("start", "one", ref=1)
        self.lead.apply("process", "Review", "New", 1)
        self.lead.apply("publish", "2")
        self.worker.apply("submit", "one", "proof", 1)
        with self.assertRaises(CoordinationError):
            self.worker.update("worker", "one", 1, {}, "done")
        self.worker.update("worker", "one", 1, {"summary": "new"}, None)
        with self.assertRaises(CoordinationError):
            self.lead.apply("approve", "one", "ok", 2)
        self.lead.apply("return", "one", "redo", 2)
        self.worker.apply("submit", "one", "proof", 3)
        self.lead.apply("approve", "one", "ok", 4)
        self.assertEqual(self.worker.overview()["runs"][0]["process"], 1)
        self.worker.apply("submit", "one", "release", 5)
        self.lead.apply("approve", "one", "ok", 6)
        with self.assertRaises(CoordinationError):
            self.worker.update("worker", "one", 2, {"summary": "different"}, "done")
        self.worker.add_attachment("worker", "one", "proof", "text/plain", b"x")
        with self.assertRaises(CoordinationError):
            self.worker.update("worker", "one", 3, {}, "done")
        self.worker.apply("submit", "one", "new proof", 8)
        self.lead.apply("approve", "one", "ok", 9)
        self.worker.update("worker", "one", 3, {}, "done")

    def test_files_findings_and_audit(self):
        viewer = self.db.bind("viewer")
        file = self.worker.add_attachment("worker", "one", "x", "text/plain", b"x")
        with self.assertRaises(CoordinationError):
            viewer.attachment("one", file["id"])
        with self.assertRaises(CoordinationError):
            viewer.claim("viewer", "two", DETAILS)
        self.worker.apply("report", "one", "issue")
        self.worker.apply("rule", "policy", "draft", ref=1)
        self.assertEqual(self.lead.overview()["documents"][0]["finding"], 1)
        self.worker.apply("correct", "1", "fix")
        self.lead.apply("verify", "1", "ok")
        self.assertEqual(viewer.overview()["findings"][0]["verified_by"], "lead")
        q = self.worker.ask("worker", "one", None, "api", "ok?", recipient="lead")
        self.lead.respond("lead", q["question"]["id"], "reply", "ok")
        self.worker.respond("worker", 1, "close", "done")
        self.assertEqual(self.worker.overview()["events"][0]["action"], "close")

    def test_rollback(self):
        source = self.root / "source.sqlite3"
        legacy = Store(source)
        legacy.claim("worker", "one", DETAILS)
        legacy.add_attachment("worker", "one", "proof", "text/plain", b"proof")
        legacy.ask("worker", "one", None, "api", "ok?", recipient="lead")
        before = rehearse(source)
        with closing(sqlite3.connect(source)) as db:
            self.assertEqual(manifest(db), before)
            self.assertFalse(db.execute("SELECT * FROM sqlite_master WHERE name='access'").fetchall())

    def test_import_never_inherits_memberships(self):
        old = self.root / "old.sqlite3"
        legacy = Store(old)
        legacy.claim("worker", "one", DETAILS)
        self.directory.import_copy(self.a, "old", old)
        new = Directory(self.root)
        self.assertEqual(new.orgs[self.a].members("old"), [])
        with self.assertRaises(CoordinationError):
            new.import_copy(self.b, "old", new.orgs[self.a].entries["old"].path)
        with self.assertRaises(psycopg.IntegrityError):
            new.import_copy(self.a, "old", old)
        with self.other.connection(write=True) as db:
            db.execute("UPDATE binding SET org=?", (self.a,))
        with self.assertRaises(CoordinationError):
            Directory(self.root)

    def test_switch(self):
        d = self.directory
        password = "temporary-test-password"
        d.accounts.save("human", password)
        for key in (self.a, self.b):
            d.grant(key, "pilot", "person", "lead", username="human")
        self.other.bind("person").claim("person", "one", dict(DETAILS, summary="unique-beta"))
        origin = "http://127.0.0.1:8877"
        with TestClient(portal(Directory(self.root), 8877), base_url=origin, headers={"Origin": origin}) as c:
            self.assertEqual(c.post("/", data=dict(username="human", password=password)).status_code, 200)
            first = c.post("/", data=dict(action="switch", key=self.a))
            self.assertIn("Workflows and knowledge", first.text)
            self.assertNotIn("unique-beta", first.text)
            self.assertIn("Activity log", c.get(f"/w/{self.a}/?view=office").text)
            self.assertIn("unique-beta", c.post("/", data=dict(action="switch", key=self.b)).text)
            self.assertEqual(c.post(f"/w/{self.a}/", data=dict(action="claim")).status_code, 404)
            d.revoke(self.b, "pilot", "person")
            self.assertEqual(c.get(f"/w/{self.b}/").status_code, 404)

    def test_admin_and_office(self):
        d = self.directory
        password = "temporary-test-password"
        d.accounts.save("human", password)
        d.accounts.save("second", password)
        d.grant(self.a, "pilot", "manager", "lead", username="human")
        d.grant(self.a, "pilot", "reader", "viewer", username="second")
        d.administrator(self.a, "manager", True)
        origin = "http://127.0.0.1:8877"
        url = f"/w/{self.a}/"
        with TestClient(portal(d, 8877), base_url=origin, headers={"Origin": origin}) as c:
            c.post("/", data=dict(username="human", password=password))
            c.post("/", data=dict(action="switch", key=self.a))
            self.assertEqual(c.post(url+"team", data=dict(project="new", role="create")).status_code, 200)
            self.assertIn("Project settings", c.get(url+"?project=new").text)
            self.assertEqual(c.get(url+"settings?project=new").status_code, 200)
            self.assertEqual(c.post("/", data=dict(action="create_org", title="Blocked")).status_code, 404)
            self.assertNotIn("New organization", c.get("/").text)
            d.set_server_admin("human", True)
            self.assertIn("New organization", c.get("/").text)
            created = c.post("/", data=dict(action="create_org", title="Third"))
            self.assertEqual(created.status_code, 200)
            key = created.url.path.split("/")[2]
            self.assertTrue(d.admin(key, "human"))
            self.assertEqual(d.orgs[key].visible("human"), ["main"])
            self.assertEqual(c.post("/", data=dict(action="create_org", title="Third")).status_code, 422)
            d.set_server_admin("human", False)
            self.assertEqual(c.get("/?new=organization").status_code, 404)
            c.post("/", data=dict(action="switch", key=self.a))
            self.assertEqual(c.post(url+"team", data=dict(project="new", login="manager", role="lead")).status_code, 422)
            c.post(url+"team", data=dict(project="new", login="reader", role="worker"))
            self.assertIn("reader", d.orgs[self.a].members("new"))
            office = url+"?project=pilot&view=office&section=documents"
            body = c.post(office, data=dict(action="office", operation="rule", subject="safe",
                          text="<script>test</script>", version="0", ref="0")).text
            self.assertIn("&lt;script&gt;test", body)
            self.assertNotIn("<script>test", body)
            c.post("/", data=dict(username="second", password=password))
            c.post("/", data=dict(action="switch", key=self.a))
            self.assertEqual(c.get(url+"team").status_code, 404)
            self.assertNotIn("Beta", c.get("/").text)
            self.assertNotIn("data-create-project", c.get(url).text)
            self.assertEqual(c.post(url+"team", data=dict(project="blocked", role="create")).status_code, 404)
            self.assertEqual(c.post(url+"settings?project=new", data=dict(login="reader", role="lead")).status_code, 404)
            self.assertNotIn("blocked", d.orgs[self.a].entries)
            self.assertEqual(c.post(office, data=dict(action="office", operation="publish",
                             subject="1", version="0", ref="0")).status_code, 422)
            self.assertEqual(c.post(url, data=dict(action="logout"), headers={"Origin": "http://other"}).status_code, 403)

    def test_project_lead_can_only_edit_existing_project_members(self):
        d = self.directory
        password = "temporary-test-password"
        for user, role in (("captain", "lead"), ("artist", "viewer"), ("outside", "worker")):
            d.accounts.save(user, password)
            d.grant(self.b if user == "outside" else self.a, "pilot", user, role, username=user)
        expires = time.time() + 3600
        self.db.grant("@operator", "artist", "viewer", expires=expires)
        origin = "http://127.0.0.1:8877"
        url = f"/w/{self.a}/settings?project=pilot"
        with TestClient(portal(d, 8877), base_url=origin, headers={"Origin": origin}) as c:
            c.post("/", data=dict(username="captain", password=password))
            page = c.post("/", data=dict(action="switch", key=self.a))
            self.assertIn("Project settings", page.text)
            self.assertNotIn("Organization settings", page.text)
            self.assertEqual(c.post(f"/w/{self.a}/team", data=dict(role="create", project="other")).status_code, 404)
            for login in ("outside", "captain"):
                self.assertEqual(c.post(url, data=dict(login=login, role="worker")).status_code, 404)
            self.assertEqual(c.post(url, data=dict(login="artist", role="worker")).status_code, 200)
            with self.db.connection() as db:
                row = db.execute("SELECT role,expires FROM access WHERE login='artist'").fetchone()
                self.assertEqual(tuple(row), ("worker", expires))
            self.db.grant("@operator", "captain", "worker")
            self.assertEqual(c.post(url, data=dict(login="artist", role="lead")).status_code, 404)

    def test_expiry_and_revision(self):
        from unittest.mock import patch
        self.db.grant("@operator", "agent", "agent", "worker", time.time()+60)
        agent = self.db.bind("agent")
        with patch("koordinator.workspace.time", return_value=time.time()+120):
            with self.assertRaises(CoordinationError):
                agent.overview()
        self.lead.apply("transfer", "one", "lead", 1)
        with self.assertRaises(CoordinationError):
            self.worker.update("worker", "one", 1, {}, "done")
        self.assertEqual(self.lead.overview()["events"][0]["action"], "transfer")

    def test_mcp(self):
        token = self.directory.grant(self.a, "pilot", "robot", "agent", sponsor="worker", expires=time.time()+180)
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream"}
        with TestClient(portal(self.directory, 8877), base_url="http://127.0.0.1:8877", headers=headers) as c:
            def call(key, name, **kwargs):
                return c.post(f"/w/{key}/mcp", json=dict(jsonrpc="2.0", id=1, method="tools/call",
                                                       params=dict(name=name, arguments=kwargs)))
            self.assertEqual(call(self.b, "coordination_projects").status_code, 401)
            self.assertIn("pilot", call(self.a, "coordination_projects").text)
            overview = call(self.a, "project_overview", project="pilot").json()["result"]["structuredContent"]
            self.assertEqual(overview["permissions"], ["attachment_add", "read", "write"])
            self.assertEqual(overview["members"], [])
            self.assertNotIn("grant", [event["action"] for event in overview["events"]])
            self.assertIn("structuredContent", call(self.a, "project_action", project="pilot",
                          action="rule", subject="Policy", text="draft").text)
            self.assertTrue(call(self.a, "project_action", project="pilot",
                            action="publish", subject="1", text="ok").json()["result"]["isError"])
            self.assertIn("structuredContent", call(self.a, "task_claim", task_id="robot-1",
                                                   summary="ok", areas=[]).text)
            self.assertTrue(call(self.a, "task_assign", task_id="robot-2", assignee="worker",
                                 summary="ok", areas=[]).json()["result"]["isError"])
            self.directory.revoke(self.a, "pilot", "worker")
            self.assertEqual(call(self.a, "coordination_projects").status_code, 401)


class BridgeTests(unittest.TestCase):
    def test_pinned_defaults_and_revocation(self):
        import json
        from koordinator.compatibility import Bridge
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "coordination.sqlite3"
            config = path.with_name("projects.json")
            config.write_text(json.dumps({"default": ["worker", "owner"]}))
            users = {"worker", "owner"}
            first = Bridge.open(path, users, "org")
            first.select("worker", None)[1].claim("worker", "one", DETAILS)
            config.write_text(json.dumps({"default": ["worker", "owner"], "other": ["worker"]}))
            second = Bridge.open(path, users, "org")
            self.assertEqual(second.visible("worker"), ["default"])
            self.assertEqual(second.select("worker", None)[0], "default")
            self.assertEqual(Store(path).snapshot("worker", "one")["tasks"][0]["revision"], 1)
            config.write_text(json.dumps({"default": ["owner"], "other": ["worker"]}))
            third = Bridge.open(path, users, "org")
            with self.assertRaises(CoordinationError):
                third.select("worker", None)
            with self.assertRaises(CoordinationError):
                Bridge.open(path, users, "different")
