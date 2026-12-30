import json
import os
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from starlette.testclient import TestClient

from koordinator import ai_gateway, drive, file_index
from koordinator.directory import Directory
from koordinator.memory.commands import execute
from koordinator.memory.worker import process_one
from koordinator.portal import portal
from koordinator.project_search import search
from tests.pg_case import PostgresCase
from tests.test_postgres import DETAILS


class ProjectSearch(PostgresCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.config = root / "models.json"
        self.enterContext(patch.dict(os.environ, KOORDINATOR_STORAGE=str(root / "files"),
                                    KOORDINATOR_PROVIDERS=str(self.config)))
        self.directory = d = Directory(root)
        self.org = d.bootstrap("Team", "amy", "test-password")
        d.accounts.save("bob", "test-password")
        d.grant(self.org, "main", "bob", "worker", username="bob")
        ws = d.orgs[self.org].entries["main"]
        self.amy, self.bob = ws.bind("amy"), ws.bind("bob")
        self.amy.claim("amy", "orders", dict(DETAILS, description="Возврат средств <script>privateData</script>"))
        self.amy.apply("knowledge", "Возвраты", "Инструкция для кассира")

    def test_rank_stems_filter_and_page(self):
        first = search(self.amy, "возврата", limit=1)
        self.assertEqual(first["items"][0]["kind"], "document")
        self.assertEqual(first["next"], 1)
        self.assertEqual(search(self.amy, "возврата", offset=1)["items"][0]["kind"], "task")
        self.assertEqual(search(self.amy, "КАССИР", source="document")["items"][0]["title"], "Возвраты")
        self.assertFalse(search(self.amy, "кассир", source="task")["items"])
        self.assertEqual(search(self.amy, "orders")["items"][0]["key"], "orders")

    def test_private_files_and_revocation(self):
        record = execute(self.amy, "create_context", dict(title="Drafts"))["id"]
        execute(self.amy, "sync", dict(context=record, title="Memo", body="Private invoices",
                                      version=1, external_id="note"))
        process_one(self.amy.path)
        raw = b"Private invoices"
        for origin, name in ((None, "private.txt"), ("context:"+record, "invoice.txt")):
            drive.upload(self.amy, name, BytesIO(raw), len(raw), origin)
            file_index.process_one(self.amy.path)
        self.assertEqual(len(search(self.amy, "invoice")["items"]), 3)
        self.assertFalse(search(self.bob, "invoice")["items"])
        execute(self.amy, "share", dict(resource=record, revision=1, visibility="restricted", people=["bob"]))
        visible = search(self.bob, "invoice")["items"]
        self.assertEqual({r["kind"] for r in visible}, {"file", "memory"})
        self.assertNotIn("private.txt", str(visible))
        execute(self.amy, "share", dict(resource=record, revision=2, visibility="private"))
        self.assertFalse(search(self.bob, "invoice")["items"])

    def test_exact_file_version_and_ancestor_permissions(self):
        for body in (b"invoice", b"receipt"):
            drive.upload(self.amy, "report.md", BytesIO(body), len(body))
            file_index.process_one(self.amy.path)
        hit, = search(self.amy, "invoice", source="file")["items"]
        self.assertEqual(hit["version"], 1)
        files, _, _ = drive.catalog(self.amy, focus=hit["key"])
        self.assertEqual([f["version"] for f in files], [1])
        self.assertEqual(drive.catalog(self.bob, focus=hit["key"])[0], [])

    def test_task_checklist_and_archive(self):
        self.amy.claim("amy", "packing", dict(DETAILS, checklist=[dict(text="Check shipments", done=True)]))
        self.amy.update("amy", "packing", 1, {}, "done")
        hit, = search(self.amy, "shipment")["items"]
        self.assertEqual(hit["key"], "packing")
        self.assertIn("Check shipments", hit["excerpt"])
        self.assertNotIn('"done"', hit["excerpt"])

    def test_model_only_sees_query(self):
        profile = dict(provider="deepseek", token="placeholder", operations=["search"])
        self.config.write_text(json.dumps({self.org: {"main": {"ai": {"flash": profile}}}}))
        routes = {k: "flash" if k == "search" else "" for k in ai_gateway.OPERATIONS}
        with self.amy.connection(write=True) as db:
            ai_gateway.configure(db, "approved", routes, "")
        answer = dict(choices=[dict(message=dict(content='{"phrases":["возврат средств"]}'))])
        origin = "http://127.0.0.1:8877"
        url = f"/w/{self.org}/?project=main&view=search"
        with patch("koordinator.memory.providers.request_json", return_value=answer) as http, \
                TestClient(portal(self.directory, 8877), base_url=origin, headers={"Origin": origin}) as c:
            c.post("/", data=dict(username="bob", password="test-password"))
            c.post("/", data=dict(action="switch", key=self.org))
            form = dict(action="search", query="refund")
            self.assertNotIn("orders", c.post(url, data=form).text)
            http.assert_not_called()
            result = c.post(url, data=dict(form, smart="1"))
            self.assertEqual(result.status_code, 200)
            self.assertIn("orders", result.text)
            self.assertNotIn("<script>privateData", result.text)
            messages = http.call_args.kwargs["payload"]["messages"]
            self.assertEqual(messages[1]["content"], "refund")
            self.assertNotIn("privateData", str(messages))
            with self.amy.connection(write=True) as db:
                ai_gateway.configure(db, "local", routes, "")
            result = search(self.bob, "orders", smart=True)
            self.assertTrue(result["fallback"])
            self.assertTrue(result["items"])
            http.assert_called_once()
