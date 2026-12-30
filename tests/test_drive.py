import json
import os
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from starlette.testclient import TestClient

from koordinator import drive
from koordinator.dashboard_views import MARKDOWN
from koordinator.directory import Directory
from koordinator.portal import portal
from koordinator.sqlite_import import import_workspace
from koordinator.storage import Storage, default, select_default
from koordinator.store import CoordinationError
from tests.pg_case import PostgresCase
from tests.test_postgres import DETAILS, ORG, synthetic_snapshot


class DriveTests(PostgresCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.config = self.root / "profiles.json"
        self.directory = Directory(self.root)
        self.org = self.directory.bootstrap("Studio", "owner", "sample-password")
        self.workspace = self.directory.orgs[self.org].entries["main"]
        self.store = self.workspace.bind("owner")
        self.scope = self.store.path
        self.config.write_text(json.dumps({self.org: {"archive": {
            "endpoint": "https://s3.example.com", "region": "us-east-1",
            "access_key": "test-key", "secret_key": "test-secret", "bucket": "private"
        }}}))
        self.enterContext(patch.dict(os.environ, KOORDINATOR_STORAGE_CONFIG=str(self.config),
                                    KOORDINATOR_STORAGE=str(self.root / "objects")))

    def test_browser_versions_and_preview(self):
        origin = "http://127.0.0.1:8877"
        url = f"/w/{self.org}/?project=main&view=drive"
        with TestClient(portal(self.directory, 8877), base_url=origin, headers={"Origin": origin}) as client:
            client.post("/", data={"username": "owner", "password": "sample-password"})
            client.post("/", data={"action": "switch", "key": self.org})
            data = {"action": "upload", "folder": "Brand"}
            for content in (b"old", b"new"):
                result = client.post(url, data=data, files={"file": ("logo.png", content)})
                self.assertEqual(result.status_code, 200)
                self.assertIn("Brand/logo.png", result.text)
                self.assertNotIn("test-secret", result.text)
            self.assertIn("Previous versions", result.text)
            current, old = drive.catalog(self.store)[0]
            self.assertEqual(current["version"], 2)
            self.assertEqual(client.get(url + "&file=" + old["id"]).content, b"old")
            src = "?project=main&view=drive&file=" + current["id"] + "&preview=1"
            self.assertIn("<img", MARKDOWN.render(f"![Logo]({src})"))
            self.assertNotIn("<img", MARKDOWN.render("![bad](https://example.com/image.jpg)"))
            self.assertEqual(client.get(url + "&file=" + current["id"] + "&preview=1").content, b"new")
            self.assertEqual(client.post(url, data=data, headers={"Origin": "https://example.com"}).status_code, 403)
            self.workspace.grant("operator", "owner", "viewer")
            self.assertNotEqual(client.get(url + "&file=" + old["id"]).status_code, 200)

    def test_permissions_and_attachments(self):
        self.store.claim("owner", "one", DETAILS)
        a = self.store.add_attachment("owner", "one", "plan.md", "text/markdown", b"first")
        with self.scope.connection() as db:
            self.assertIsNone(db.execute("SELECT content FROM task_attachment").fetchone()[0])
        drive.upload(self.store, "Tasks/one/plan.md", BytesIO(b"new"), 3)
        self.assertEqual(self.store.attachment("one", a["id"])["content"], b"first")
        self.workspace.grant("owner", "worker", "worker")
        self.workspace.grant("owner", "bot", "agent", "owner", 2102444800)
        with self.assertRaises(CoordinationError):
            select_default(self.scope, "worker", "archive")
        with self.assertRaises(CoordinationError):
            drive.catalog(self.workspace.bind("bot"))
        with self.assertRaises(CoordinationError):
            drive.prepare(self.store, "../file", 10)
        with self.assertRaises(CoordinationError):
            Storage(self.scope).check("../other")
        self.assertEqual(default(self.scope), "local")

    def test_signed_upload_and_switch(self):
        with patch("botocore.client.BaseClient._make_api_call", return_value={"ContentLength": 4}):
            select_default(self.scope, "owner", "archive")
            ticket = drive.prepare(self.store, "images/a.png", 4)
            fields = parse_qs(urlsplit(ticket["url"]).query)
            self.assertIn("if-none-match", fields["X-Amz-SignedHeaders"][0])
            self.assertIn("content-length", fields["X-Amz-SignedHeaders"][0])
            select_default(self.scope, "owner", "local")
            self.workspace.grant("owner", "other", "worker")
            with self.assertRaises(CoordinationError):
                drive.finish(self.workspace.bind("other"), ticket["key"])
            identifier = drive.finish(self.store, ticket["key"])
            self.assertEqual(drive.lookup(self.store, identifier)["backend"], "archive")
            with self.assertRaises(CoordinationError):
                drive.finish(self.store, ticket["key"])
            with patch("koordinator.storage.Storage.read") as reader:
                reader.return_value.__enter__.side_effect = [BytesIO(b"data"), BytesIO(b"oops")]
                with self.assertRaises(CoordinationError):
                    drive.migrate(self.scope, "local")
            self.assertEqual(drive.lookup(self.store, identifier)["backend"], "archive")

    def test_storage_failure_is_not_a_local_fallback(self):
        with patch("botocore.client.BaseClient._make_api_call", side_effect=OSError("test-secret")):
            with self.assertRaisesRegex(CoordinationError, "^Storage unavailable$"):
                select_default(self.scope, "owner", "archive")
        self.assertEqual(default(self.scope), "local")
        with patch("botocore.client.BaseClient._make_api_call", return_value={}):
            select_default(self.scope, "owner", "archive")
        self.config.write_text("{}")
        with self.assertRaises(CoordinationError):
            drive.upload(self.store, "test.txt", BytesIO(b"data"), 4)
        self.assertEqual(drive.catalog(self.store)[0], [])
        self.assertFalse((self.root / "objects").exists())

    def test_search_pages_and_totals(self):
        for name in ("Brand/Logo.png", "Brand/photo.png", "Other/video.mp4"):
            drive.upload(self.store, name, BytesIO(b"data"), 4)
        with patch.object(drive, "PAGE_SIZE", 1):
            page, totals, more = drive.catalog(self.store, "brand/")
            self.assertTrue(more)
            self.assertEqual(totals, {"local": 12})
            self.assertEqual(page[0]["path"], "Brand/Logo.png")
            page, _, more = drive.catalog(self.store, "brand/", 1)
            self.assertFalse(more)
            self.assertEqual(page[0]["path"], "Brand/photo.png")

    def test_legacy_migration(self):
        source = self.root / "source"
        source.mkdir()
        synthetic_snapshot(source)
        target = self.root / "target"
        import_workspace(source, target)
        user = Directory(target).orgs[ORG].entries["pilot"].bind("lead")
        file = user.snapshot("lead", "one")["tasks"][0]["attachments"][0]
        self.assertEqual(drive.migrate(user.path), 1)
        self.assertEqual(drive.migrate(user.path), 0)
        self.assertEqual(user.attachment("one", file["id"])["content"], b"proof")
