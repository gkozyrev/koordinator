import json
import os
import time
import unittest
import zipfile
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from starlette.testclient import TestClient

from koordinator import drive, file_index
from koordinator.directory import Directory
from koordinator.memory.commands import execute
from koordinator.memory.worker import process_one
from koordinator.portal import portal
from koordinator.store import CoordinationError
from tests.pg_case import PostgresCase
from tests.test_postgres import DETAILS


class Extraction(unittest.TestCase):
    def test_local_formats(self):
        for fmt, data, expected in (("yaml", b"key: 1", "key: int"),
                                    ("json", b'{"value": true}', "value: bool"),
                                    ("csv", b"id,active\n1,false", "active: bool")):
            body, schema, partial = file_index.extract(fmt, data)
            self.assertIn(expected, schema)
            self.assertEqual(body, data.decode())
            self.assertFalse(partial)

    def test_zip_only_lists_members(self):
        archive = BytesIO()
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("../../private.txt", "secret" * 100000)
            z.writestr("nested.zip", b"no recursion")
        body = file_index.extract("zip", archive.getvalue())[0]
        self.assertIn("private.txt", body)
        self.assertIn("nested.zip", body)
        self.assertNotIn("secret", body)

    def test_office(self):
        from docx import Document
        import openpyxl
        doc = Document()
        doc.add_paragraph("header")
        doc.add_table(rows=1, cols=1).cell(0, 0).text = "cell"
        out = BytesIO()
        doc.save(out)
        self.assertEqual(file_index.extract("docx", out.getvalue())[0], "header\ncell")
        workbook = openpyxl.Workbook()
        workbook.active.append(["sample", 123])
        out = BytesIO()
        workbook.save(out)
        self.assertIn("sample\t123", file_index.extract("xlsx", out.getvalue())[0])


class Boundaries(PostgresCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, KOORDINATOR_STORAGE=str(root / "files")))
        self.directory = d = Directory(root)
        self.key = d.bootstrap("Team", "amy", "test-password")
        d.accounts.save("bob", "test-password")
        d.grant(self.key, "main", "bob", "worker", username="bob")
        self.token = d.grant(self.key, "main", "bot", "agent", sponsor="amy", expires=time.time()+180)
        ws = d.orgs[self.key].entries["main"]
        self.amy, self.bob = ws.bind("amy"), ws.bind("bob")
        self.url = f"/w/{self.key}/?project=main&view="

    def add(self, name, text, origin=None):
        data = text.encode()
        key = drive.upload(self.amy, name, BytesIO(data), len(data), origin)
        self.assertTrue(file_index.process_one(self.amy.path))
        return key

    def test_personal_and_knowledge(self):
        identifier = self.add("same.md", "confidential")
        self.assertEqual(drive.catalog(self.bob), ([], {}, False))
        other = drive.upload(self.bob, "same.md", BytesIO(b"ok"), 2)
        self.assertEqual(drive.lookup(self.bob, other)["version"], 1)
        self.assertEqual(self.bob.overview()["documents"], [])
        with self.assertRaises(CoordinationError):
            drive.to_knowledge(self.bob, identifier, "stolen")
        drive.to_knowledge(self.amy, identifier, "Public copy")
        self.assertEqual(self.bob.overview()["documents"][0]["body"], "confidential")
        with self.assertRaises(CoordinationError):
            drive.lookup(self.bob, identifier)

    def test_revoked_dependency(self):
        def memory(operation, **fields):
            return execute(self.amy, operation, fields)
        private = memory("create_context", title="private")["id"]
        public = memory("create_context", title="visible")["id"]
        memory("share", resource=public, revision=1, visibility="inherited")
        original = memory("sync", context=private, body="original", title="note", external_id="note", version=1)["resource"]
        process_one(self.amy.path)
        result = memory("save_result", context=public, body="derived", title="derived", external_id="r",
                        version=1, originals=[original])["resource"]
        process_one(self.amy.path)
        key = self.add("restricted.md", "needle", f"result:{result}:1")
        self.assertFalse(drive.catalog(self.bob, "needle")[0])
        memory("share", resource=private, revision=1, visibility="restricted", people=["bob"])
        self.assertEqual(drive.catalog(self.bob, "needle")[0][0]["id"], key)
        memory("share", resource=private, revision=2, visibility="private")
        self.assertEqual(drive.catalog(self.bob, "needle"), ([], {}, False))
        for read in (drive.lookup, drive.read_index):
            with self.assertRaises(CoordinationError):
                read(self.bob, key)

    def test_provider_disabled_and_tags(self):
        with patch("koordinator.memory.providers.request_json") as model:
            key = self.add("plan.md", "industrial")
            with self.assertRaises(CoordinationError):
                file_index.request_analysis(self.amy, key)
            model.assert_not_called()
            file_index.configure(self.amy, ["text"], ["text"])
            model.return_value = {"choices": [{"message": {"content": json.dumps({
                "tags": ["blueprints"], "description": "project description"})}}]}
            with patch("koordinator.ai_gateway.project_config", return_value={"models": {"files": {
                    "model": "sample", "enabled": True, "url": "https://example.org"}}}):
                file_index.request_analysis(self.amy, key)
                file_index.process_one(self.amy.path)
            self.assertEqual(model.call_count, 1)
            self.assertTrue(drive.catalog(self.amy, "blueprints")[0])
            self.assertEqual(drive.catalog(self.bob, "blueprints"), ([], {}, False))

    def test_browser_and_mcp(self):
        key = self.add("private.md", "labsecret")
        self.amy.claim("amy", "one", DETAILS)
        a = self.amy.add_attachment("amy", "one", "report.md", "text/markdown", b"sensitive")
        origin = "http://127.0.0.1:8877"
        with TestClient(portal(self.directory, 8877), base_url=origin, headers={"Origin": origin}) as c:
            c.post("/", data={"username": "bob", "password": "test-password"})
            c.post("/", data={"action": "switch", "key": self.key})
            for action in ("file", "text"):
                self.assertNotEqual(c.get(self.url + "drive&" + action + "=" + key).status_code, 200)
            result = c.post(self.url+"search", data=dict(action="search", query="labsecret"))
            self.assertEqual(result.status_code, 200)
            self.assertNotIn("private.md", result.text)
            self.assertNotIn(key, result.text)
            def call(name, **args):
                headers = {"Authorization": f"Bearer {self.token}", "Accept": "application/json, text/event-stream"}
                params = dict(name=name, arguments=dict(project="main", **args))
                return c.post(f"/w/{self.key}/mcp", headers=headers,
                              json=dict(jsonrpc="2.0", id=1, method="tools/call", params=params)).json()["result"]
            self.assertTrue(call("task_attachment_get", task_id="one", attachment_id=a["id"])["isError"])
            hits = call("project_search", query="one", source="task")
            self.assertEqual(hits["structuredContent"]["items"][0]["key"], "one")
            self.assertEqual(call("project_search", query="report.md")["structuredContent"]["items"], [])
            self.assertEqual(call("project_search", query="labsecret")["structuredContent"]["items"], [])
            status = call("coordination_status", task_id="one")
            self.assertFalse(status["isError"])
            self.assertNotIn("report.md", str(status))

    def test_scoped_policy_and_vision(self):
        with self.assertRaises(CoordinationError):
            file_index.configure(self.bob, ["image"], ["image"])
        file_index.configure(self.amy, ["image"], ["image"])
        text = self.add("skip.md", "nothing")
        self.assertEqual(drive.read_index(self.amy, text)["state"], "off")
        import base64
        png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
        image = drive.upload(self.amy, "sample.png", BytesIO(png), len(png))
        file_index.process_one(self.amy.path)
        with patch("koordinator.ai_gateway.project_config", return_value={"models": {"vision": {
                "model": "vision", "enabled": True, "url": "https://example.org"}}}), \
                patch("koordinator.memory.providers.request_json") as model:
            model.return_value = {"choices": [{"message": {"content": json.dumps({
                "tags": ["screen"], "description": "checkout", "ocr": "payment"})}}]}
            file_index.request_analysis(self.amy, image)
            file_index.process_one(self.amy.path)
            self.assertEqual(drive.read_index(self.amy, image)["body"], "payment")
            self.assertFalse(drive.catalog(self.bob, "payment")[0])
            file_index.configure(self.amy, ["image", "text"], [])
            while file_index.process_one(self.amy.path):
                pass
            self.assertEqual(model.call_count, 1)
            self.assertFalse(drive.catalog(self.amy, "payment")[0])
            self.assertEqual(drive.read_index(self.amy, text)["body"], "nothing")

    def test_task_areas_and_document_source(self):
        self.amy.claim("amy", "one", DETAILS | {"areas": ["checkout"]})
        key = self.add("plan.md", "notes", "task:one")
        self.assertEqual(drive.catalog(self.bob, "#checkout")[0][0]["id"], key)
        doc = drive.to_knowledge(self.amy, key, "Shared article")
        linked = self.add("guide.txt", "instructions", f"document:{doc}")
        self.assertEqual(drive.catalog(self.bob, "Shared article")[0][0]["id"], linked)
        with self.assertRaises(CoordinationError):
            self.add("lost.md", "text", "task:missing")


class PDF(unittest.TestCase):
    def test_pdf(self):
        from pypdf import PdfWriter
        out = BytesIO()
        pdf = PdfWriter()
        pdf.add_blank_page(width=100, height=100)
        pdf.write(out)
        self.assertEqual(file_index.extract("pdf", out.getvalue())[1], "PDF · 1")
