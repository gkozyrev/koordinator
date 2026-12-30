import os
import re
import secrets
import tempfile
from pathlib import Path
from unittest.mock import patch

from starlette.testclient import TestClient

from koordinator.directory import Directory
from koordinator.portal import portal
from koordinator.invitations import manage_request
from tests.pg_case import PostgresCase


class Invitations(PostgresCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.directory = Directory(Path(root))
        self.password = secrets.token_urlsafe(24)
        self.key = self.directory.bootstrap("Studio", "owner", self.password)
        self.org = self.directory.orgs[self.key]
        self.team = f"/w/{self.key}/team"
        origin = "http://127.0.0.1:8877"
        self.client = self.enterContext(TestClient(portal(self.directory, 8877), base_url=origin,
                                                    headers={"Origin": origin}))
        self.login("owner")
        self.enterContext(patch.dict(os.environ, {"KOORDINATOR_SMTP_HOST": ""}))

    def login(self, name):
        self.client.post("/", data=dict(username=name, password=self.password))
        self.client.post("/", data=dict(action="switch", key=self.key))

    def invite(self, action="personal", **fields):
        response = self.client.post(self.team, data=dict(invite_action=action, **fields))
        self.assertEqual(response.status_code, 200)
        return re.search(r'http://127.0.0.1:8877/join/[\w-]+', response.text).group()

    def join(self, url, name):
        return self.client.post(url, data=dict(username=name, password=self.password))

    def test_personal(self):
        self.assertNotIn('name="email"', self.client.get(self.team).text)
        url = self.invite(project="main", role="worker")
        self.assertNotIn(url, self.client.get(self.team).text)
        self.client.cookies.clear()
        page = self.client.get(url)
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.headers["Referrer-Policy"], "strict-origin")
        self.assertIn('class="login-logo"', page.text)
        for origin in ("null", "https://other.example"):
            self.assertEqual(self.client.post(url, headers={"Origin": origin},
                                              data=dict(username="sam", password=self.password)).status_code, 403)
        self.assertEqual(self.client.post(url, data=dict(username="sam", password="short")).status_code, 422)
        self.assertEqual(self.join(url, "sam").status_code, 200)
        self.assertIn("sam", self.org.members("main"))
        self.assertEqual(self.join(url, "other").status_code, 404)
        self.assertIsNone(self.directory.accounts.get("other"))
        self.login("sam")
        self.assertEqual(self.client.get(self.team).status_code, 404)
        self.assertEqual(self.client.post(self.team, data=dict(invite_action="shared")).status_code, 404)
        self.assertEqual(self.client.post(self.team, data=dict(role="create", project="private")).status_code, 404)
        self.assertNotIn("private", self.org.entries)
        self.assertEqual(self.client.get(f"/w/{self.key}/").status_code, 200)

    def test_shared(self):
        url = self.invite("shared")
        for login in ("sam", "lee"):
            self.assertEqual(self.join(url, login).status_code, 200)
            self.assertIsNone(self.directory.accounts.get(login))
            self.assertNotIn(login, self.org.members("main"))
        self.assertEqual(self.join(url, "sam").status_code, 422)
        self.assertIn("Join requests", self.client.get(self.team).text)
        self.assertEqual(self.client.post(self.team, data=dict(invite_action="approve", item=1,
                                                               project="main", role="agent")).status_code, 422)
        self.client.post(self.team, data=dict(invite_action="approve", item=1, project="main", role="viewer"))
        self.assertIn("sam", self.org.members("main"))
        self.client.post(self.team, data=dict(invite_action="decline", item=2))
        self.assertIsNone(self.directory.accounts.get("lee"))
        self.assertEqual(self.join(url, "kim").status_code, 200)
        other = self.directory.create("Other")
        self.directory.project(other, "main")
        self.directory.accounts.save("second", self.password)
        self.directory.grant(other, "main", "owner", "lead", username="second")
        self.directory.administrator(other, "owner", True)
        with self.assertRaises(ValueError):
            manage_request(self.directory.orgs[other], "owner", "approve", 3, "main", "lead")
        self.client.post(self.team, data=dict(invite_action="revoke", item=1))
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertNotIn("kim", self.client.get(self.team).text)
        self.assertIn("sam", self.org.members("main"))

    def test_existing_account_and_revoked_issuer(self):
        self.directory.accounts.save("alex", self.password)
        link = self.invite(project="main", role="worker")
        wrong = self.client.post(link, data=dict(username="alex", password=secrets.token_urlsafe(24)))
        self.assertEqual(wrong.status_code, 422)
        self.assertNotIn("alex", self.org.members("main"))
        self.assertEqual(self.join(link, "alex").status_code, 200)
        second = self.invite(project="main", role="lead")
        self.directory.administrator(self.key, "owner", False)
        self.assertEqual(self.join(second, "newuser").status_code, 422)
        self.assertIsNone(self.directory.accounts.get("newuser"))

    def test_email_and_fallback(self):
        with patch.dict(os.environ, {"KOORDINATOR_SMTP_HOST":"smtp.example.org",
                                     "KOORDINATOR_SMTP_FROM":"team@example.org", "KOORDINATOR_SMTP_USER":""}), \
                patch("koordinator.invitations.smtplib.SMTP") as smtp:
            mail = smtp.return_value.__enter__.return_value
            url = self.invite(project="main", role="viewer", email="sam@example.org")
            mail.starttls.assert_called_once()
            message = mail.send_message.call_args.args[0]
            self.assertIn(url, message.get_content())
            self.assertEqual(message["To"], "sam@example.org")
            mail.send_message.side_effect = OSError("down")
            fallback = self.invite(project="main", role="worker", email="lee@example.org")
            self.assertEqual(self.join(fallback, "lee").status_code, 200)

    def test_delegation(self):
        import time

        token = self.directory.grant(self.key, "main", "bot", "agent", sponsor="owner", expires=time.time()+3600)
        def call(name, **args):
            response = self.client.post(f"/w/{self.key}/mcp", headers={
                "Authorization": "Bearer " + token, "Accept": "application/json, text/event-stream"},
                json=dict(jsonrpc="2.0", id=1, method="tools/call",
                          params=dict(name=name, arguments={"project": "main", **args})))
            result = response.json()["result"]
            return None if result.get("isError") else result["structuredContent"]

        self.assertEqual(call("team_capabilities")["tools"], [])
        self.assertIsNone(call("invite_member", role="worker"))
        grant = dict(invite_action="delegate", project="main", agent="bot", limit="worker")
        self.assertEqual(self.client.post(self.team, data=dict(grant, invite="on", review="on",
                                                              list="on")).status_code, 200)
        self.assertEqual(call("team_capabilities")["roles"], ["viewer", "worker"])
        self.assertIsNone(call("invite_member", role="lead"))
        personal = call("invite_member", role="worker", email="sam@example.org")
        self.assertEqual(personal["delivery"], "link")
        self.assertEqual(self.join(personal["private_link"], "sam").status_code, 200)
        self.assertIn({"login":"sam", "role":"worker"}, call("list_members")["members"])
        shared = call("create_join_link")
        self.join(shared["private_link"], "jo")
        self.join(shared["private_link"], "lee")
        queue = call("list_join_requests")["requests"]
        self.assertEqual(len(queue), 2)
        self.assertIsNone(call("approve_join_request", request_id=queue[0]["id"], role="lead"))
        self.assertIsNotNone(call("approve_join_request", request_id=queue[0]["id"], role="viewer"))
        self.assertIsNotNone(call("reject_join_request", request_id=queue[1]["id"]))
        self.assertIsNotNone(call("revoke_invitation", invitation_id=shared["invitation_id"]))
        self.assertEqual(self.client.get(shared["private_link"]).status_code, 404)
        self.assertIn("jo", self.org.members("main"))
        self.assertNotIn("lee", self.org.members("main"))
        self.client.post(self.team, data=grant)
        self.assertIsNone(call("create_join_link"))
        self.assertIsNone(call("list_members"))

    def test_project_boundary_and_regrant(self):
        import time

        expires = time.time() + 3600
        self.directory.project(self.key, "other")
        self.directory.grant(self.key, "other", "owner", "lead", username="owner")
        for project in ("main", "other"):
            self.directory.grant(self.key, project, "robot", "agent", sponsor="owner", expires=expires)
        from koordinator import invitations, team
        team.delegate(self.org, "owner", "main", "robot", ["invite"], "worker")
        team.delegate(self.org, "owner", "other", "robot", ["review"], "worker")
        link, number = invitations.create(self.org, "robot", delegated_project="main")
        self.join("/join/" + link, "candidate")
        with self.assertRaises(ValueError):
            manage_request(self.org, "robot", "approve", 1, "other", "worker", delegated=True)
        self.directory.revoke(self.key, "main", "robot")
        self.directory.grant(self.key, "main", "robot", "agent", sponsor="owner", expires=expires)
        with self.directory.path.connection() as db:
            self.assertEqual(team.capabilities(db, self.org, "main", "robot")["tools"], [])
            self.assertIn("approve_join_request", team.capabilities(db, self.org, "other", "robot")["tools"])
        self.assertNotIn("candidate", self.org.members("other"))

    @patch.dict(os.environ, KOORDINATOR_PUBLIC_URL="https://portal.example:8443/")
    def test_public_connection(self):
        origin = "https://portal.example:8443"
        with TestClient(portal(self.directory, 8877), base_url=origin,
                        headers={"Origin": origin, "Host": "127.0.0.1:8877"}) as browser:
            browser.post("/", data=dict(username="owner", password=self.password))
            browser.post("/", data=dict(action="switch", key=self.key))
            path = f"/w/{self.key}/connect?project=main"
            self.assertIn("Copy configuration", browser.get(path).text)
            editor = f"/w/{self.key}/?project=main&view=office&section=documents&editor=new"
            preview = dict(action="document_preview", text="**Public preview**")
            self.assertEqual(browser.post(editor, data=preview, headers={"Origin": "https://elsewhere.example"}).status_code, 403)
            self.assertIn("<strong>Public preview</strong>", browser.post(editor, data=preview).text)
            data = dict(action="create", client="codex")
            self.assertEqual(browser.post(path, data=data, headers={"Origin": "https://elsewhere.example"}).status_code, 403)
            response = browser.post(path, data=data, headers={"X-Forwarded-Host": "elsewhere.example"})
            config = response.json()
            self.assertNotIn("content-disposition", response.headers)
            self.assertEqual(config["url"], origin + f"/w/{self.key}/mcp")
            result = browser.post(config["url"], headers={"Host": "portal.example:8443",
                "Authorization": "Bearer " + config["token"], "Accept": "application/json, text/event-stream"},
                json=dict(jsonrpc="2.0", id=1, method="tools/call",
                          params=dict(name="project_overview", arguments={"project": "main"})))
            self.assertFalse(result.json()["result"].get("isError"))

    def test_self_service_connection(self):
        path = f"/w/{self.key}/connect?project=main"
        data = dict(action="create", client="codex", days="7")
        owner = self.client.post(path, data=data).json()
        url = self.invite(project="main", role="worker")
        self.client.cookies.clear()
        self.assertNotEqual(self.client.post(path, data=data).status_code, 200)
        self.join(url, "sam")
        self.login("sam")
        self.assertIn("Connect your AI", self.client.get(f"/w/{self.key}/").text)
        self.assertEqual(self.client.post(path.replace("main", "hidden"), data=data).status_code, 403)
        self.assertEqual(self.client.post(path, data=dict(action="revoke", agent=owner["agent"])).status_code, 403)
        response = self.client.post(path, data=data)
        self.assertEqual(response.headers["cache-control"], "no-store")
        config = response.json()
        listing = self.client.get(path).text
        self.assertIn(config["agent"], listing)
        self.assertNotIn(config["token"], listing)
        self.assertNotIn(owner["agent"], listing)

        def call():
            return self.client.post(config["url"], headers={
                "Authorization": "Bearer " + config["token"], "Accept": "application/json, text/event-stream"},
                json=dict(jsonrpc="2.0", id=1, method="tools/call",
                          params=dict(name="team_capabilities", arguments={"project": "main"})))
        self.assertEqual(call().json()["result"]["structuredContent"]["tools"], [])
        self.client.post(path, data=dict(action="revoke", agent=config["agent"]))
        self.assertEqual(call().status_code, 401)
        self.directory.grant(self.key, "main", "sam", "viewer", username="sam")
        self.assertEqual(self.client.post(path, data=data).status_code, 403)

    def test_self_service_memory_boundary(self):
        from koordinator.memory.commands import execute
        from datetime import datetime, timezone, timedelta
        store = self.org.entries["main"].bind("owner")
        context = execute(store, "create_context", dict(title="Personal"))["id"]
        url = f"/w/{self.key}/connect?project=main"
        data = dict(action="create", client="codex")
        self.assertEqual(self.client.post(url, data=dict(data, expiration="2001-01-01")).status_code, 403)
        future = datetime.now(timezone.utc).date()+timedelta(days=3)
        timed = self.client.post(url, data=dict(data, expiration=future.isoformat())).json()
        self.assertEqual(datetime.fromtimestamp(timed["expires"], timezone.utc).date(), future)
        issued = self.client.post(url, data=dict(data, permanent="yes")).json()
        self.assertIsNone(issued["expires"])
        self.assertIn("No expiration", self.client.get(url).text)

        def inspect():
            return self.client.post(issued["url"], headers={"Authorization": "Bearer " + issued["token"],
                                    "Accept": "application/json, text/event-stream"},
                                    json=dict(jsonrpc="2.0", id=1, method="tools/call",
                                              params=dict(name="memory_inspect", arguments=dict(
                                                  project="main", request=dict(resource=context)))))
        self.assertTrue(inspect().json()["result"]["isError"])
        execute(store, "delegate", dict(scope=context, agent=issued["agent"], actions=["read"]))
        self.assertEqual(inspect().json()["result"]["structuredContent"]["title"], "Personal")
        self.client.post(url, data=dict(action="revoke", agent=issued["agent"]))
        self.assertEqual(inspect().status_code, 401)

    def test_workspace_preview(self):
        for asset in ("workspace.css", "workspace.js"):
            self.assertEqual(self.client.get("/assets/" + asset).status_code, 200)
        url = f"/w/{self.key}/?project=main&view=office&section=documents&editor=new"
        fields = dict(action="document_preview", text="## Title\n\n<script>alert(1)</script>")
        result = self.client.post(url, data=fields)
        self.assertEqual(result.headers["X-Document-Preview"], "1")
        self.assertIn("<h2>Title</h2>", result.text)
        self.assertNotIn("<script>", result.text)
        self.assertEqual(self.client.post(url, data=dict(fields, text="x"*8001)).status_code, 422)

    def test_release_pages_and_document(self):
        base = f"/w/{self.key}/"
        for path in ["team", "connect?project=main", "?project=main&account=1", "?project=main&view=memory",
                     *["?project=main&view="+name for name in
                       ("ai", "inbox", "questions", "drive", "archive", "tasks", "search", "decisions", "overlaps")],
                     *["?project=main&view=office&section="+name for name in
                       ("documents", "summary", "events", "findings", "runs")]]:
            result = self.client.get(base+path)
            self.assertEqual(result.status_code, 200, path)
            for component in ('class="shell ws"', 'class="rail"', 'class="ws-top"', 'id="project"'):
                self.assertEqual(result.text.count(component), 1, (path, component))
        url = base+"?project=main&view=office&section=documents&editor=new"
        saved = self.client.post(url, data=dict(action="office", operation="knowledge", subject="Playbook",
                                 text="**Check** <script>unsafe()</script>", version=0, ref=0))
        self.assertIn("<strong>Check</strong>", saved.text)
        self.assertNotIn("<script>unsafe()", saved.text)

    def test_company_picker_only_switches_to_visible_projects(self):
        second = self.directory.create("Second company")
        for project in ("sales", "unlisted"):
            self.directory.project(second, project)
        self.directory.grant(second, "sales", "owner", "worker", username="owner")
        page = self.client.get(f"/w/{self.key}/?project=main").text
        self.assertIn("Second company", page)
        self.assertNotIn("unlisted", page)
        denied = self.client.post("/", data=dict(action="switch", key=second, project="unlisted"))
        self.assertEqual(denied.status_code, 404)
        selected = self.client.post("/", data=dict(action="switch", key=second, project="sales"))
        self.assertEqual(selected.status_code, 200)
        self.assertEqual(selected.url.path, f"/w/{second}/")
        self.assertEqual(selected.url.params["project"], "sales")
        self.assertEqual(self.client.get(self.team).status_code, 404)
