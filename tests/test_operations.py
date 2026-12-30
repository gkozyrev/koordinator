import os
import shutil
import tempfile
from io import BytesIO
from pathlib import Path
from time import time
from unittest import skipUnless
from unittest.mock import patch

from starlette.testclient import TestClient

from koordinator import backups, drive, invitations
from koordinator.directory import Directory
from koordinator.portal import portal
from koordinator.store import CoordinationError
from tests.pg_case import PostgresCase


class Operations(PostgresCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, KOORDINATOR_STORAGE=str(root / "storage"),
                                     KOORDINATOR_BACKUPS=str(root / "snapshots")))
        self.d = d = Directory(root)
        self.password = "operations-test-password"
        self.key = d.bootstrap("First", "owner", self.password)
        self.org = d.orgs[self.key]
        self.base = f"/w/{self.key}/"
        self.store = self.org.entries["main"]
        d.accounts.save("employee", self.password)
        d.grant(self.key, "main", "artist", "worker", username="employee")
        self.origin = "http://127.0.0.1:8877"

    def client(self, username="owner"):
        c = self.enterContext(TestClient(portal(self.d, 8877), base_url=self.origin, headers={"Origin": self.origin}))
        c.post("/", data=dict(username=username, password=self.password))
        c.post("/", data=dict(action="switch", key=self.key))
        return c

    def test_expiry_and_offboard(self):
        d = self.d
        expiry = time() + 1800
        self.store.grant("owner", "artist", "worker", expires=expiry)
        d.project(self.key, "second")
        d.grant(self.key, "second", "artist", "worker", username="employee")
        other = d.create_organization("Other", "owner")
        d.grant(other, "main", "artist", "worker", username="employee")
        d.administrator(self.key, "artist", True)
        invitations.create(self.org, "artist")
        token = d.grant(self.key, "second", "bot", "agent", sponsor="artist", permanent=True)
        c = self.client()
        url = self.base + "team"
        self.assertEqual(c.post(url, data=dict(project="main", login="artist", role="lead")).status_code, 200)
        with self.store.connection() as db:
            self.assertEqual(db.execute("SELECT expires FROM access WHERE login='artist'").fetchone()[0], expiry)
        self.assertEqual(c.post(url, data=dict(login="artist", role="offboard")).status_code, 200)
        self.assertEqual(d.memberships("employee"), {other: "artist"})
        with d.path.connection() as db:
            self.assertFalse(db.execute("SELECT active FROM invitation WHERE issuer='artist'").fetchone()[0])
        d.grant(self.key, "second", "artist", "worker", username="employee")
        response = c.post(self.base + "mcp", headers={"Authorization": "Bearer " + token}, json={})
        self.assertEqual(response.status_code, 401)
        self.assertNotIn("bot", self.org.members("second"))

    def test_offboard_after_last_project_was_disabled(self):
        self.d.grant(self.key, "main", "bot", "agent", sponsor="artist", permanent=True)
        self.d.revoke(self.key, "main", "artist")
        c = self.client()
        url = self.base + "team"
        self.assertIn('value="offboard"', c.get(url).text)
        self.assertNotIn('value="offboard"', c.post(url, data=dict(login="artist", role="offboard")).text)
        self.d.grant(self.key, "main", "artist", "worker", username="employee")
        self.assertNotIn("bot", self.org.members("main"))

    def test_server_admin_and_organization_roles(self):
        c = self.client()
        url = self.base + "server?project=main"
        self.assertIn("Server administrators", c.get(url).text)
        self.assertEqual(c.post(url, data=dict(action="promote", username="employee")).status_code, 200)
        self.assertTrue(self.d.server_admin("employee"))
        c.post(url, data=dict(action="demote", username="employee"))
        self.assertFalse(self.d.server_admin("employee"))
        c.post(self.base+"team", data=dict(login="artist", role="admin"))
        self.assertTrue(self.d.admin(self.key, "artist"))
        c.post("/", data=dict(username="employee", password=self.password))
        c.post("/", data=dict(action="switch", key=self.key))
        for route in [url, "/?server=1"]:
            self.assertEqual(c.get(route).status_code, 404)
            self.assertEqual(c.post(route, data=dict(action="daily")).status_code, 404)
            self.assertEqual(c.post(route, data=dict(action="promote", username="employee")).status_code, 404)

    def test_mcp_activity(self):
        token = self.d.grant(self.key, "main", "robot", "agent", sponsor="artist", permanent=True)
        c = self.client("employee")
        url = self.base + "connect?project=main"
        self.assertIn("No MCP requests yet", c.get(url).text)
        for name in ("coordination_projects", "unknown_tool"):
            c.post(self.base+"mcp", headers={"Authorization": "Bearer "+token,
                   "Accept": "application/json, text/event-stream"},
                   json=dict(jsonrpc="2.0", id=1, method="tools/call", params=dict(name=name, arguments={})))
        body = c.get(url+"&check=1").text
        self.assertIn("MCP requests · 2", body)
        self.assertIn("Errors · 1", body)
        self.assertNotIn(token, body)
        self.assertEqual(c.post(self.base+"team", data=dict(role="offboard", login="owner")).status_code, 404)

    @skipUnless(shutil.which("pg_dump") and shutil.which("pg_restore"), "PostgreSQL utilities required")
    def test_backup(self):
        scope = self.d.path
        drive.upload(self.store.bind("owner"), "sample.txt", BytesIO(b"data"), 4)
        with self.assertRaises(CoordinationError):
            backups.configure(scope, "employee", "run")
        backups.configure(scope, "owner", "daily")
        backups.tick(scope)
        with scope.connection() as db:
            state = db.execute("SELECT * FROM backup_state").fetchone()
        self.assertIsNone(state["failure"])
        folder = backups.destination(scope) / state["archive"]
        self.assertEqual(next((folder / "storage" / self.store.path.name).iterdir()).read_bytes(), b"data")
        backups.tick(scope)
        self.assertEqual(len(list(folder.parent.iterdir())), 1)
        backups.configure(scope, "owner", "run")
        with patch.object(backups, "snapshot", side_effect=OSError("private")), self.assertLogs("koordinator.backups"):
            backups.tick(scope)
        with scope.connection() as db:
            self.assertEqual(tuple(db.execute("SELECT failure,archive FROM backup_state").fetchone()),
                             ("OSError", state["archive"]))
