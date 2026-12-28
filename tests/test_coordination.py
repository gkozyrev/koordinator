import asyncio
import socket
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import httpx
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from koordinator.accounts import WebPasswords
from koordinator.projects import Projects
from koordinator.server import create_app
from koordinator.store import Store

TOKENS = {"alice": "g" * 48, "bob": "v" * 48}
PASSWORDS = {"alice": "test-only-password-one", "bob": "test-only-password-two"}


class StoreTests(unittest.TestCase):
    def test_migrates_legacy_question_and_keeps_ids_and_decisions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "legacy.sqlite3"
            store = Store(path)
            for user in TOKENS:
                store.claim(user, user, {"summary": user, "areas": []})
            with sqlite3.connect(path) as db:
                db.execute("ALTER TABLE question RENAME TO fixture_initial_question")
                db.executescript("""
                    CREATE TABLE question (
                        id INTEGER PRIMARY KEY,
                        source TEXT NOT NULL REFERENCES task(id),
                        target TEXT NOT NULL REFERENCES task(id),
                        first_task TEXT NOT NULL, second_task TEXT NOT NULL, area TEXT NOT NULL,
                        sender TEXT NOT NULL, recipient TEXT NOT NULL, message TEXT NOT NULL,
                        reply TEXT, decision TEXT, updated_at TEXT NOT NULL
                    );
                    CREATE UNIQUE INDEX one_pending_question
                    ON question (first_task, second_task, area) WHERE decision IS NULL;
                    INSERT INTO question VALUES (17, 'alice', 'bob', 'alice', 'bob',
                        'api:test', 'alice', 'bob', 'Question', 'Reply', 'Decision',
                        '2026-11-30T10:31:14+00:00');
                """)
            migrated = Store(path)
            existing = migrated.question(17)
            self.assertEqual(existing["decision"], "Decision")
            self.assertEqual(existing["decided_by"], "alice")
            direct = migrated.ask("alice", None, None, "api:test", "New question", recipient="bob")
            self.assertEqual(direct["question"]["id"], 18)
            self.assertEqual(Store(path).question(17), existing)
            self.assertIsNone(Store(path).question(18)["source"])

    def test_explicit_rename_updates_tasks_and_questions(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "coordination.sqlite3"
            store = Store(db)
            details = {"summary": "Test task", "areas": [], "merge_requests": [], "blocker": None}
            store.claim("former", "older", details)
            store.claim("bob", "current", details)
            store.ask("former", "older", "current", "backend:test", "Renamed sender")
            store.ask("bob", "current", "older", "frontend:test", "Renamed recipient")
            store.rename_user("former", "alice")
            for _ in range(2):
                projects = Projects.load(db, {"alice", "bob"})
                _, migrated = projects.select("alice", "default")
                snapshot = migrated.snapshot("alice", "older")
                self.assertEqual(snapshot["tasks"][0]["owner"], "alice")
                self.assertEqual(snapshot["questions"][0]["sender"], "alice")
                self.assertEqual(snapshot["questions"][1]["recipient"], "alice")
                self.assertEqual(projects.visible("former"), [])

    def test_simultaneous_claims_have_one_winner(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / "race.sqlite3")
            start = Barrier(2)

            def claim(name):
                start.wait(timeout=5)
                return store.claim(name, "same-task", {"summary": name, "areas": []})

            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(claim, TOKENS))
            self.assertEqual(sum(result["created"] for result in results), 1)
            self.assertEqual(sum(result["claimed"] for result in results), 1)
            self.assertEqual(results[0]["task"]["owner"], results[1]["task"]["owner"])


class MCPTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.explicit_project_client = None
        self.db = Path(temp.name) / "test.sqlite3"
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        self.addCleanup(listener.close)
        port = listener.getsockname()[1]
        self.url = f"http://127.0.0.1:{port}/mcp"
        self.db.with_name("projects.json").write_text(
            '{"default": ["alice", "bob"], "another": ["alice"]}'
        )
        projects = Projects.load(self.db, set(TOKENS))
        passwords = WebPasswords(self.db.with_name("web-accounts.sqlite3"))
        for user, password in PASSWORDS.items():
            await asyncio.to_thread(passwords.save, user, password)
        app = create_app(
            projects, TOKENS, self.url, port, "https://192.0.2.5:8443/mcp", {"alice"},
            ("https://coordinator.example/mcp",), passwords=passwords, decision_owners={"default": "alice"},
        )
        self.server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
        self.background = asyncio.create_task(self.server.serve(sockets=[listener]))
        self.addAsyncCleanup(self.stop_server)
        async with asyncio.timeout(5):
            while not self.server.started:
                if self.background.done():
                    self.background.result()
                    self.fail("HTTP server stopped during startup")
                await asyncio.sleep(0.01)

    async def stop_server(self):
        self.server.should_exit = True
        await asyncio.wait_for(self.background, timeout=5)

    def client(self, user):
        return httpx.AsyncClient(headers={"Authorization": f"Bearer {TOKENS[user]}"}, trust_env=False)

    async def tool(self, session, name, arguments, *, error=False):
        if session is self.explicit_project_client and name != "coordination_projects":
            arguments = {"project": "default", **arguments}
        result = await session.call_tool(name, arguments)
        self.assertEqual(result.isError, error, result.content)
        if error:
            return result.content[0].text
        self.assertIsNotNone(result.structuredContent)
        return result.structuredContent

    async def test_authentication(self):
        async with httpx.AsyncClient(trust_env=False) as client:
            for headers in ({}, {"Authorization": "Bearer invalid"}):
                response = await client.post(self.url, headers=headers)
                self.assertEqual(response.status_code, 401)

    async def test_dashboard_authentication_and_escaping(self):
        Store(self.db).claim("alice", "only-local", {
            "summary": "<script>window.test = 1</script>",
            "areas": [],
            "merge_requests": [],
            "blocker": None,
        })
        async with httpx.AsyncClient(trust_env=False) as client:
            url = self.url.removesuffix("mcp")
            anonymous = await client.get(url)
            self.assertEqual(anonymous.status_code, 200)
            self.assertIn('type="password"', anonymous.text)
            self.assertNotIn("only-local", anonymous.text)
            other_users_token = ("alice", TOKENS["bob"])
            denied = await client.get(url, auth=other_users_token)
            self.assertIn('type="password"', denied.text)
            headers = {"Origin": url.rstrip("/")}
            await client.post(url, headers=headers, data={"username": "bob", "password": PASSWORDS["bob"]})
            page = await client.get(url)
            self.assertEqual(page.status_code, 200)
            self.assertIn("only-local", page.text)
            self.assertNotIn("another", page.text)
            hidden = await client.get(f"{url}?project=another")
            self.assertEqual(hidden.status_code, 404)
            await client.post(url, headers=headers, data={"username": "alice", "password": PASSWORDS["alice"]})
            other_project = await client.get(f"{url}?project=another")
            self.assertEqual(other_project.status_code, 200)
            self.assertNotIn("only-local", other_project.text)
            self.assertIn("&lt;script&gt;", page.text)
            self.assertNotIn("<script>", page.text)

    async def test_public_form_requires_allowed_user_and_secure_session(self):
        url = self.url.removesuffix("mcp") + "?project=default"
        headers = {
            "X-Coordination-Public": "1",
            "Origin": "https://192.0.2.5:8443",
            "Host": "192.0.2.5:8443",
        }
        async with httpx.AsyncClient(trust_env=False) as browser:
            denied = await browser.post(url, headers=headers, data={"username": "bob", "password": PASSWORDS["bob"]})
            self.assertEqual(denied.status_code, 403)
            credentials = {"username": "alice", "password": PASSWORDS["alice"]}
            rejected_origin = await browser.post(url, headers={**headers, "Origin": "https://other.example"},
                                                 data=credentials)
            self.assertEqual(rejected_origin.status_code, 403)
            login = await browser.post(url, headers=headers, data=credentials)
            self.assertEqual(login.status_code, 303)
            self.assertEqual(login.headers["location"], "/?project=default")
            cookie = login.headers["set-cookie"]
            self.assertIn("httponly", cookie.lower())
            self.assertIn("secure", cookie.lower())
            signed_cookie = cookie.split(";", 1)[0]
            page = await browser.get(url, headers={**headers, "Cookie": signed_cookie})
            self.assertIn("Workspace navigation", page.text)
            bad_cookie = await browser.get(url, headers={**headers, "Cookie": signed_cookie + "garbage"})
            self.assertIn('type="password"', bad_cookie.text)
            logout = await browser.post(url, headers={**headers, "Cookie": signed_cookie}, data={"action": "logout"})
            self.assertEqual(logout.status_code, 303)
            self.assertIn("__Host-coordination=null", logout.headers["set-cookie"])
            domain_headers = {**headers, "Origin": "https://coordinator.example", "Host": "coordinator.example"}
            domain_login = await browser.post(url, headers=domain_headers, data=credentials)
            self.assertEqual(domain_login.status_code, 303)
            wrong_host = await browser.get(url, headers={**headers, "Host": "other.example"})
            self.assertEqual(wrong_host.status_code, 404)

    async def test_password_change_invalidates_old_sessions_and_mcp_token_cannot_log_in(self):
        url = self.url.removesuffix("mcp")
        headers = {"Origin": url.rstrip("/")}
        before = PASSWORDS["alice"]
        after = "new-test-only-password"
        async with (httpx.AsyncClient(trust_env=False) as browser,
                    httpx.AsyncClient(trust_env=False) as other):
            for name, password in (("alice", TOKENS["alice"]), ("former", before)):
                denied = await browser.post(url, headers=headers, data={"username": name, "password": password})
                self.assertEqual(denied.status_code, 403)
            credentials = {"username": "alice", "password": before}
            for client in (browser, other):
                self.assertEqual((await client.post(url, headers=headers, data=credentials)).status_code, 303)
            change = {"action": "password", "current": before, "replacement": after, "confirmation": after}
            self.assertEqual((await browser.post(url + "?account=1", headers=headers, data=change)).status_code, 303)
            self.assertIn("Workspace navigation", (await browser.get(url)).text)
            self.assertIn('name="password"', (await other.get(url)).text)
            self.assertEqual((await other.post(url, headers=headers, data=credentials)).status_code, 403)
            credentials["password"] = after
            self.assertEqual((await other.post(url, headers=headers, data=credentials)).status_code, 303)

    async def test_agent_question_link_opens_human_decision_and_agent_can_read_it(self):
        store = Store(self.db)
        details = {"summary": "Test task", "areas": ["api:balance"], "merge_requests": [], "blocker": None}
        store.claim("bob", "source", details)
        store.claim("alice", "target", details)
        root = self.url.removesuffix("mcp")
        origin = {"Origin": root.rstrip("/")}
        async with (
            self.client("bob") as http,
            streamable_http_client(self.url, http_client=http) as (reader, writer, _),
            ClientSession(reader, writer) as agent,
            httpx.AsyncClient(trust_env=False) as browser,
        ):
            await agent.initialize()
            result = await self.tool(agent, "coordination_ask", {
                "project": "default", "source": "source", "target": "target",
                "area": "api:balance", "message": "Need a human decision.",
            })
            question = result["question"]
            suffix = f'?project=default&question={question["id"]}'
            self.assertEqual(question["url"], "https://coordinator.example/" + suffix)
            self.assertIn('name="password"', (await browser.get(root + suffix)).text)
            login = await browser.post(root + suffix, headers=origin, data={
                "username": "alice", "password": PASSWORDS["alice"],
            })
            self.assertEqual(login.headers["location"], "/" + suffix)
            page = await browser.get(root + suffix)
            self.assertIn("Need a human decision.", page.text)
            self.assertIn("Record decision", page.text)
            decision = "Keep the API field until the UI ships."
            saved = await browser.post(root + suffix, headers=origin, data={
                "action": "close", "question_id": question["id"], "text": decision,
            })
            self.assertEqual(saved.headers["location"], "/" + suffix)
            self.assertIn("Decision · alice", (await browser.get(root + suffix)).text)
            recorded = await self.tool(agent, "coordination_status", {"project": "default", "question_id": question["id"]})
            self.assertEqual(recorded["question"]["decision"], decision)
            self.assertEqual(recorded["question"]["decided_by"], "alice")
            self.assertEqual(store.snapshot("bob", "source")["tasks"][0]["status"], "active")

    async def test_browser_tasks_search_questions_and_archive(self):
        root = self.url.removesuffix("mcp")
        headers = {"Origin": root.rstrip("/")}
        async with httpx.AsyncClient(trust_env=False) as browser:
            login = await browser.post(root, headers=headers, data={"username": "alice", "password": PASSWORDS["alice"]})
            self.assertEqual(login.status_code, 303)
            project = root + "?project=default"
            wrong_project = root + "?project=unknown"
            task_form = {"action": "claim", "task_id": "ui-edit", "summary": "A test change", "areas": "api:migration"}
            self.assertEqual((await browser.post(wrong_project, data=task_form, headers=headers)).status_code, 404)
            created = await browser.post(project, data=task_form, headers=headers)
            self.assertEqual(created.status_code, 303)
            self.assertIn("task=ui-edit", created.headers["location"])
            search = await browser.get(project + "&q=test")
            self.assertIn("A test change", search.text)
            no_match = await browser.get(project + "&q=absent")
            self.assertIn("No results", no_match.text)
            self.assertNotIn("A test change", no_match.text)

            store = Store(self.db)
            store.claim("bob", "peer", {
                "summary": "Peer change", "areas": ["api:migration"], "merge_requests": [], "blocker": None,
            })
            question = {"action": "ask", "source": "ui-edit", "target": "peer", "area": "api:migration", "message": "Shared contract?"}
            self.assertEqual((await browser.post(project, data=question, headers=headers)).status_code, 303)
            self.assertIn("Shared contract?", (await browser.get(project + "&view=questions")).text)
            update = {**task_form, "action": "update", "revision": 1, "status": "done", "blocker": "", "merge_requests": ""}
            self.assertEqual((await browser.post(project, data=update, headers=headers)).status_code, 303)
            self.assertEqual((await browser.post(project, data=update, headers=headers)).status_code, 422)
            self.assertIn("A test change", (await browser.get(project + "&view=archive")).text)
            self.assertNotIn("A test change", (await browser.get(project)).text)
            self.assertEqual(store.snapshot("alice", "ui-edit")["tasks"][0]["status"], "done")
            self.assertEqual((await browser.get(root + "assets/app.css")).status_code, 200)

    async def test_two_agents_coordinate_and_keep_the_decision(self):
        async with (
            self.client("alice") as former_http,
            self.client("bob") as bob_http,
            streamable_http_client(self.url, http_client=former_http) as (g_in, g_out, _),
            streamable_http_client(self.url, http_client=bob_http) as (v_in, v_out, _),
            ClientSession(g_in, g_out) as former,
            ClientSession(v_in, v_out) as bob,
        ):
            self.explicit_project_client = former
            await former.initialize()
            await bob.initialize()
            area = "api:payouts.status"
            claim = {"task_id": "ui-142", "summary": "Display payout status", "areas": [area]}
            first = await self.tool(bob, "task_claim", claim)
            self.assertEqual(first["task"]["owner"], "bob")
            projects = await self.tool(former, "coordination_projects", {})
            self.assertEqual(projects["projects"], ["another", "default"])
            projects = await self.tool(bob, "coordination_projects", {})
            self.assertEqual(projects["projects"], ["default"])
            missing = await former.call_tool("coordination_status", {})
            self.assertTrue(missing.isError)
            await self.tool(bob, "task_claim", {**claim, "project": "another"}, error=True)
            other = await self.tool(former, "task_claim", {**claim, "project": "another"})
            self.assertTrue(other["created"])
            self.assertEqual(other["overlaps"], [])
            await self.tool(bob, "coordination_status", {"project": "another"}, error=True)
            duplicate = await self.tool(former, "task_claim", claim)
            self.assertFalse(duplicate["claimed"])

            second = await self.tool(former, "task_claim", {
                "task_id": "api-147", "summary": "Add pending status", "areas": [area.upper()],
            })
            self.assertEqual(second["overlaps"], [{"task_id": "ui-142", "owner": "bob", "areas": [area]}])
            mr = "https://gitlab.com/example-team/example/-/merge_requests/147"
            update = {"task_id": "api-147", "revision": 1, "merge_requests": [mr]}
            await self.tool(bob, "task_update", update, error=True)
            changed = await self.tool(former, "task_update", update)
            self.assertEqual(changed["task"]["merge_requests"], [mr])
            await self.tool(former, "task_update", update, error=True)

            question = {"source": "api-147", "target": "ui-142", "area": area, "message": "Can UI display pending?"}
            asked = await self.tool(former, "coordination_ask", question)
            question_id = asked["question"]["id"]
            await self.tool(former, "coordination_respond", {
                "project": "another", "question_id": question_id, "action": "close", "text": "Invalid",
            }, error=True)
            duplicate = await self.tool(bob, "coordination_ask", {**question, "source": "ui-142", "target": "api-147"})
            self.assertFalse(duplicate["created"])
            self.assertEqual(duplicate["question"]["id"], question_id)
            await self.tool(bob, "coordination_respond", {
                "question_id": question_id, "action": "reply", "text": "Yes, if UI ships first.",
            })
            decision = "Ship UI first, then start returning pending."
            await self.tool(former, "coordination_respond", {
                "question_id": question_id, "action": "close", "text": decision,
            })
            await self.tool(former, "task_update", {"task_id": "api-147", "revision": 2, "status": "done"})
            status = await self.tool(bob, "coordination_status", {})
            self.assertEqual(status["you"], "bob")
            self.assertEqual([task["id"] for task in status["tasks"]], ["ui-142"])
            self.assertEqual(status["questions"], [])
            history = await self.tool(bob, "coordination_status", {"task_id": "ui-142"})
            self.assertEqual(history["questions"][0]["decision"], decision)

        persisted = Store(self.db).snapshot("alice", "api-147")
        self.assertEqual(persisted["tasks"][0]["merge_requests"], [mr])
        self.assertEqual(persisted["questions"][0]["decision"], decision)

    async def test_direct_questions_assignments_and_materials_over_mcp(self):
        async with (
            self.client("alice") as georgy_http,
            self.client("bob") as bob_http,
            streamable_http_client(self.url, http_client=georgy_http) as (g_in, g_out, _),
            streamable_http_client(self.url, http_client=bob_http) as (v_in, v_out, _),
            ClientSession(g_in, g_out) as georgy,
            ClientSession(v_in, v_out) as bob,
        ):
            self.explicit_project_client = georgy
            await georgy.initialize()
            await bob.initialize()
            note = {"area": "api:materials", "message": "Where is the plan?"}
            questions = []
            for sender, recipient, login in ((georgy, bob, "bob"), (bob, georgy, "alice")):
                args = {**note, "recipient": login}
                asked = await self.tool(sender, "coordination_ask", args)
                question = asked["question"]
                self.assertTrue(asked["created"])
                self.assertIsNone(question["source"])
                self.assertIsNone(question["target"])
                self.assertEqual(question["recipient"], login)
                questions.append(question["id"])
                repeated = await self.tool(sender, "coordination_ask", args)
                self.assertFalse(repeated["created"])
                self.assertEqual(repeated["question"]["id"], question["id"])
                answer = {"question_id": question["id"], "action": "reply", "text": "In the task card."}
                await self.tool(sender, "coordination_respond", answer, error=True)
                await self.tool(recipient, "coordination_respond", answer)
                status = await self.tool(sender, "coordination_status", {"question_id": question["id"]})
                self.assertEqual(status["question"]["reply"], answer["text"])
            self.assertNotEqual(*questions)

            materials = {
                "title": "Task materials", "description": "**Full description**", "plan": "## Plan",
                "checklist": [{"text": "Read plan"}],
            }
            for sender, recipient, login in ((georgy, bob, "bob"), (bob, georgy, "alice")):
                task_id = f"assigned-{login}"
                args = {"task_id": task_id, "assignee": login, "summary": "Short scope", "areas": [],
                        "materials": materials}
                result = await self.tool(sender, "task_assign", args)
                self.assertTrue(result["created"])
                self.assertEqual(result["task"]["owner"], login)
                duplicate = await self.tool(sender, "task_assign", {**args, "summary": "Do not replace"})
                self.assertFalse(duplicate["created"])
                self.assertEqual(duplicate["task"]["summary"], "Short scope")
                card = await self.tool(recipient, "coordination_status", {"task_id": task_id})
                self.assertEqual(card["tasks"][0]["plan"], "## Plan")
                toggle = {"task_id": task_id, "revision": 1, "index": 0, "done": True}
                await self.tool(sender, "task_checklist_set", toggle, error=True)
                changed = await self.tool(recipient, "task_checklist_set", toggle)
                self.assertTrue(changed["task"]["checklist"][0]["done"])
                await self.tool(recipient, "task_checklist_set", toggle, error=True)
                upload = {"task_id": task_id, "name": "plan.md", "media_type": "text/markdown",
                          "content_base64": "IyBQbGFu"}
                await self.tool(sender, "task_attachment_add", upload, error=True)
                await self.tool(recipient, "task_attachment_add", {**upload, "content_base64": "!"}, error=True)
                attachment = await self.tool(recipient, "task_attachment_add", upload)
                self.assertEqual(attachment["size"], 6)
                self.assertEqual(attachment, await self.tool(recipient, "task_attachment_add", upload))
                card = await self.tool(sender, "coordination_status", {"task_id": task_id})
                self.assertEqual(card["tasks"][0]["attachments"], [attachment])
                get_file = {"task_id": task_id, "attachment_id": attachment["id"]}
                payload = await self.tool(sender, "task_attachment_get", get_file)
                self.assertEqual(payload["content_base64"], upload["content_base64"])
                await self.tool(georgy, "task_attachment_get", {**get_file, "project": "another"}, error=True)
            await self.tool(georgy, "coordination_ask", {**note, "recipient": "bob", "project": "another"},
                            error=True)
            await self.tool(georgy, "task_assign", {**args, "assignee": "bob", "project": "another"}, error=True)

    async def test_dashboard_assigns_questions_and_shares_materials(self):
        root = self.url.removesuffix("mcp")
        headers = {"Origin": root.rstrip("/")}
        project = root + "?project=default"
        async with (httpx.AsyncClient(trust_env=False) as georgy,
                    httpx.AsyncClient(trust_env=False) as bob,
                    httpx.AsyncClient(trust_env=False) as anonymous):
            for user, client in (("alice", georgy), ("bob", bob)):
                login = await client.post(root, headers=headers, data={"username": user, "password": PASSWORDS[user]})
                self.assertEqual(login.status_code, 303)
            listing = await georgy.get(project + "&view=questions")
            self.assertIn('name="recipient"', listing.text)
            question = await georgy.post(project, headers=headers, data={
                "action": "ask", "recipient": "bob", "area": "ui:materials", "message": "Read the plan?",
            })
            self.assertEqual(question.status_code, 303)
            page = await bob.get(root.rstrip("/") + question.headers["location"])
            self.assertIn("Read the plan?", page.text)
            self.assertIn("Reply to question", page.text)
            self.assertNotIn('class="question-tasks"', page.text)

            task_id = "web-materials"
            assigned = await georgy.post(project, headers=headers, data={
                "action": "claim", "assignee": "bob", "task_id": task_id, "summary": "Web scope",
                "title": "Task from Georgy", "description": "**Full scope**", "plan": "# Actual plan\n\n<script>test</script>",
                "checklist": "[ ] Ship",
            })
            self.assertEqual(assigned.status_code, 303)
            detail = project + f"&task={task_id}"
            page = await bob.get(detail)
            self.assertIn("Task from Georgy", page.text)
            self.assertIn("<strong>Full scope</strong>", page.text)
            self.assertIn("<h1>Actual plan</h1>", page.text)
            self.assertIn("&lt;script&gt;test&lt;/script&gt;", page.text)
            data = {"task_id": task_id, "action": "checklist", "revision": 1, "index": 0, "done": "true"}
            self.assertEqual((await bob.post(detail, headers=headers, data=data)).status_code, 303)
            contents = (
                b"# Attached plan\n\n"
                b"| Field | Limit |\n| --- | ---: |\n| Keep | `90 days` |\n\n"
                b"- First **step**\n- Second ~~step~~\n\n"
                b"```text\nselect 1\n```\n\n"
                b"<script>alert(1)</script>"
            )
            files = {"file": ("plan.md", contents, "text/markdown")}
            upload = {"action": "attachment", "task_id": task_id}
            self.assertEqual((await georgy.post(detail, headers=headers, data=upload, files=files)).status_code, 422)
            self.assertEqual((await bob.post(detail, headers=headers, data=upload, files=files)).status_code, 303)
            task = Store(self.db).snapshot("bob", task_id)["tasks"][0]
            self.assertTrue(task["checklist"][0]["done"])
            attachment = task["attachments"][0]
            download = detail + f"&attachment={attachment['id']}"
            fetched = await georgy.get(download)
            self.assertEqual(fetched.content, contents)
            self.assertIn("attachment;", fetched.headers["content-disposition"])
            self.assertNotIn("content-disposition", (await anonymous.get(download)).headers)
            unavailable = download.replace("project=default", "project=another")
            self.assertEqual((await georgy.get(unavailable)).status_code, 404)

            question = await bob.post(project, headers=headers, data={
                "action": "ask", "source": task_id, "recipient": "alice",
                "area": "ui:materials", "message": "See this file in the question.",
            })
            self.assertEqual(question.status_code, 303)
            question_url = root.rstrip("/") + question.headers["location"]
            store = Store(self.db)
            additional = [
                store.add_attachment("bob", task_id, f"extra-{number}.md", "text/markdown",
                                     f"# Hidden Markdown {number}".encode())
                for number in range(1, 5)
            ]
            materials = await georgy.get(question_url)
            self.assertNotIn('id="file-preview"', materials.text)
            self.assertNotIn("Attached plan", materials.text)
            self.assertNotIn("Hidden Markdown", materials.text)
            for item in additional:
                self.assertIn(item["name"], materials.text)
            self.assertIn("Plan and files", materials.text)
            self.assertIn("plan.md", materials.text)
            self.assertIn("<h1>Actual plan</h1>", materials.text)
            self.assertIn(f"preview={attachment['id']}#file-preview", materials.text)
            preview = await georgy.get(question_url + f"&preview={attachment['id']}")
            self.assertIn("<h1>Attached plan</h1>", preview.text)
            self.assertEqual(preview.text.count('id="file-preview"'), 1)
            self.assertNotIn("Hidden Markdown", preview.text)
            self.assertIn('Close preview</a>', preview.text)
            self.assertIn('href="' + question.headers["location"].replace("&", "&amp;") + '#question-materials"', preview.text)
            selected = await georgy.get(question_url + f"&preview={additional[-1]['id']}")
            self.assertIn("<h1>Hidden Markdown 4</h1>", selected.text)
            self.assertNotIn("Attached plan", selected.text)
            self.assertNotIn("Hidden Markdown 1", selected.text)
            self.assertNotIn('id="file-preview"', (await georgy.get(question_url)).text)
            self.assertIn('class="markdown-table"', preview.text)
            self.assertIn('<th class="align-right">Limit</th>', preview.text)
            self.assertIn('<td class="align-right"><code>90 days</code></td>', preview.text)
            self.assertNotIn('style="text-align:right"', preview.text)
            self.assertIn("<li>First <strong>step</strong></li>", preview.text)
            self.assertIn("<s>step</s>", preview.text)
            self.assertIn('<pre><code class="language-text">select 1', preview.text)
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", preview.text)
            self.assertNotIn("<script>alert(1)</script>", preview.text)
            self.assertNotIn("Attached plan", (await anonymous.get(question_url + f"&preview={attachment['id']}")).text)
            self.assertEqual((await georgy.get(question_url + "&preview=" + "0" * 64)).status_code, 404)
