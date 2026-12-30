import os
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from starlette.testclient import TestClient

from koordinator.directory import Directory
from koordinator.portal import portal
from koordinator.store import CoordinationError
from tests.pg_case import PostgresCase


class KeyPermissions(PostgresCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, KOORDINATOR_STORAGE=str(root / "files")))
        self.directory = d = Directory(root)
        self.password = secrets.token_urlsafe(24)
        self.org = d.bootstrap("Team", "amy", self.password)
        d.accounts.save("bob", self.password)
        d.grant(self.org, "main", "bob", "worker", username="bob")
        self.ws = d.orgs[self.org].entries["main"]
        self.path = f"/w/{self.org}/connect?project=main"
        origin = "http://127.0.0.1:8877"
        self.client = self.enterContext(TestClient(portal(d, 8877), base_url=origin, headers={"Origin": origin}))
        self.login("amy")

    def login(self, name):
        self.client.cookies.clear()
        self.client.post("/", data=dict(username=name, password=self.password))
        self.client.post("/", data=dict(action="switch", key=self.org))

    def issue(self, **fields):
        response = self.client.post(self.path, data=dict(action="create", client="codex", days="7", **fields))
        self.assertEqual(response.status_code, 200)
        self.key = response.json()

    def call(self, tool, **args):
        headers = {"Authorization": "Bearer " + self.key["token"], "Accept": "application/json, text/event-stream"}
        params = dict(name=tool, arguments=dict(project="main", **args))
        response = self.client.post(f"/w/{self.org}/mcp", headers=headers,
                                    json=dict(jsonrpc="2.0", id=1, method="tools/call", params=params))
        return response.json()["result"]

    def edit(self, *permissions):
        return self.client.post(self.path, data=dict(action="permissions", agent=self.key["agent"],
                                                     permission=["read", *permissions]))

    def test_new_key_form_defaults(self):
        form = self.client.get(self.path).text.split("data-connect>", 1)[1].split("</form>", 1)[0]
        self.assertIn('value="attachment_add" checked', form)
        self.assertNotIn('value="attachment_get" checked', form)

    def test_existing_key_attachment_round_trip(self):
        self.issue()
        self.assertEqual(self.call("project_overview")["structuredContent"]["permissions"], ["attachment_add", "read", "write"])
        self.assertFalse(self.call("task_claim", task_id="research", summary="Report", areas=["report"])["isError"])
        self.assertFalse(self.call("task_update", task_id="research", revision=1, status="done")["isError"])
        upload = dict(task_id="research", name="report.md", media_type="text/markdown", content_base64="dGVzdA==")
        result = self.call("task_attachment_add", **upload)
        self.assertFalse(result["isError"])
        read = dict(task_id="research", attachment_id=result["structuredContent"]["id"])
        self.assertTrue(self.call("task_attachment_get", **read)["isError"])
        self.assertEqual(self.call("coordination_status", task_id="research")["structuredContent"]["tasks"][0]["status"], "done")
        self.assertNotIn("report.md", str(self.call("coordination_status", task_id="research")))
        self.assertEqual(self.edit("write").status_code, 200)
        self.assertNotIn("key_permissions", {e["action"] for e in self.ws.bind("bob").overview()["events"]})
        self.assertIn("key_permissions", {e["action"] for e in self.ws.bind("amy").overview()["events"]})
        self.assertEqual(self.edit("attachment_get").status_code, 200)
        self.assertEqual(self.call("task_attachment_get", **read)["structuredContent"]["content_base64"], "dGVzdA==")
        self.assertTrue(self.call("task_attachment_add", **upload)["isError"])
        self.assertTrue(self.call("task_claim", task_id="blocked", summary="No", areas=["report"])["isError"])
        self.assertEqual(self.edit("write").status_code, 200)
        self.assertTrue(self.call("task_attachment_get", **read)["isError"])
        self.assertTrue(self.call("task_attachment_add", **upload)["isError"])

    def test_one_token_separate_project_grants(self):
        self.issue(permission=["read", "write", "attachment_get"])
        other = self.directory.project(self.org, "second")
        self.directory.grant(self.org, "second", "amy", "lead", username="amy")
        login = self.key["agent"]
        self.directory.grant(self.org, "second", login, "agent", sponsor="amy", permanent=True)
        self.assertEqual(other.bind(login).permissions(), {"read", "write", "attachment_add"})
        self.assertIn("attachment_get", self.ws.bind(login).permissions())
        self.assertEqual(self.edit("write", "attachment_add").status_code, 200)
        self.assertEqual(other.bind(login).permissions(), {"read", "write", "attachment_add"})

    def test_sponsor_ceiling_and_reset(self):
        self.issue(permission=["read", "write", "assign", "manage", "attachment_add"])
        self.assertFalse(self.call("task_assign", task_id="first", assignee="bob", summary="Test", areas=["api"])["isError"])
        self.assertFalse(self.call("project_action", action="process", subject="Example", text="Review")["isError"])
        with self.assertRaises(CoordinationError):
            self.ws.bind(self.key["agent"]).apply("publish", "1")
        self.assertTrue(self.call("project_action", action="approve", subject="first", text="OK")["isError"])
        self.assertTrue(self.call("task_attachment_add", task_id="first", name="a.txt",
                                  media_type="text/plain", content_base64="YQ==")["isError"])
        self.assertEqual(self.edit("write", "files").status_code, 403)
        self.login("bob")
        self.assertEqual(self.edit("write").status_code, 403)
        self.ws.grant("@operator", "amy", "worker")
        permissions = self.call("project_overview")["structuredContent"]["permissions"]
        self.assertEqual(permissions, ["attachment_add", "read", "write"])
        login = self.key["agent"]
        self.directory.revoke(self.org, "main", login)
        self.directory.grant(self.org, "main", login, "agent", sponsor="bob", permanent=True)
        self.assertEqual(self.call("project_overview")["structuredContent"]["permissions"], ["attachment_add", "read", "write"])
        self.assertEqual(self.edit("write", "manage").status_code, 403)
        self.assertEqual(self.edit("write", "assign").status_code, 403)
