import json
import os
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from starlette.testclient import TestClient

from koordinator import ai_gateway as gateway, drive, file_index
from koordinator.directory import Directory
from koordinator.memory import providers
from koordinator.memory.commands import execute
from koordinator.memory.worker import process_one
from koordinator.portal import portal
from koordinator.store import CoordinationError
from tests.pg_case import PostgresCase


class Gateway(PostgresCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.directory = d = Directory(root)
        self.org = d.bootstrap("Office", "owner", "test-password")
        d.accounts.save("worker", "test-password")
        d.grant(self.org, "main", "worker", "worker", username="worker")
        self.store = d.orgs[self.org].entries["main"].bind("owner")
        self.scope = self.store.path
        self.config = root / "models.json"
        self.enterContext(patch.dict(os.environ, KOORDINATOR_PROVIDERS=str(self.config),
                                    KOORDINATOR_STORAGE=str(root / "files")))
        self.data = {"ai": {
            "flash": dict(provider="deepseek", token="fictional-key", operations=["files", "classification", "vision"],
                          max_tokens=500, input_usd="1", output_usd="2"),
            "private": dict(provider="ollama", model="demo", operations=["files", "classification"]),
            "vector": dict(provider="ollama", model="embed", operations=["embeddings"])}}
        self.config.write_text(json.dumps({self.org: {"main": self.data}}))
        self.routes = dict(files="flash", classification="flash", vision="", embeddings="vector")

    def configure(self, mode="approved", budget=""):
        with self.scope.connection(write=True) as db:
            gateway.configure(db, mode, self.routes, budget)

    def resolve(self, op="files"):
        with self.scope.connection() as db:
            return gateway.resolve(db, op)

    def test_request_usage_and_budget(self):
        with self.assertRaises(CoordinationError):
            self.resolve()
        self.configure(budget="1")
        result = dict(usage=dict(prompt_tokens=21, completion_tokens=7),
                      choices=[dict(message=dict(content='{"tags":[["review"]]}'))])
        with patch.object(providers, "request_json", return_value=result) as http:
            tags = providers.model_tags(self.resolve("classification"), ["confidential"], {"review": {}})
            self.assertEqual(tags, [["review"]])
            self.assertEqual(http.call_args.args[0], gateway.DEEPSEEK)
            payload = http.call_args.kwargs["payload"]
            self.assertEqual(payload["thinking"], {"type": "disabled"})
            self.assertEqual(payload["response_format"]["type"], "json_object")
            with self.scope.connection() as db:
                row = db.execute("SELECT * FROM ai_usage").fetchone()
                self.assertEqual(row["estimated_usd"], Decimal("0.000035"))
                self.assertEqual(row["input_tokens"], 21)
                self.assertNotIn("confidential", str(row))
                self.assertNotIn("fictional-key", str(row))
            self.configure(budget="0.000035")
            with self.assertRaises(CoordinationError):
                providers.model_tags(self.resolve("classification"), ["more"], {})
            self.assertEqual(http.call_count, 1)

    def test_revocation_and_local_only(self):
        self.configure()
        stale = self.resolve()
        self.configure("local")
        with patch.object(providers, "request_json") as http:
            with self.assertRaises(CoordinationError):
                gateway.send(stale, {"messages": []})
            http.assert_not_called()
        self.routes["files"] = "private"
        self.configure("local")
        self.assertTrue(self.resolve()["local"])
        self.assertTrue(self.resolve("embeddings")["local"])
        self.configure("off")
        with self.assertRaises(CoordinationError):
            self.resolve("embeddings")

    def test_context_blocks_derived_material_and_drive(self):
        self.configure()
        def memory(operation, **fields):
            return execute(self.store, operation, fields)
        key = memory("create_context", title="local")["id"]
        other = memory("create_context", title="other")["id"]
        original = memory("sync", context=key, body="secret", title="A", external_id="A", version=1)["resource"]
        process_one(self.scope)
        with self.scope.connection(write=True) as db:
            db.execute("INSERT INTO ai_context VALUES(?,'local')", (key,))
        file_index.configure(self.store, ["text"], ["text"])
        identifier = drive.upload(self.store, "secret.md", BytesIO(b"secret"), 6, "context:" + key)
        with patch.object(providers, "request_json") as http:
            with self.assertRaises(CoordinationError):
                file_index.request_analysis(self.store, identifier)
            memory("save_result", context=other, body="derived", title="result", external_id="r",
                   version=1, mode="llm", originals=[original])
            self.assertTrue(process_one(self.scope))
            http.assert_not_called()

    def test_embedding_profiles_with_same_model_stay_separate(self):
        self.data["ai"]["second"] = dict(self.data["ai"]["vector"], url="https://example.org/v1/embeddings")
        self.config.write_text(json.dumps({self.org: {"main": self.data}}))
        self.configure()
        key = execute(self.store, "create_context", {"title": "Notes"})["id"]
        execute(self.store, "sync", dict(context=key, body="sample", title="A", external_id="A", version=1, embed=True))
        response = dict(data=[dict(index=0, embedding=[1, 0])])
        with patch.object(providers, "request_json", return_value=response):
            self.assertTrue(process_one(self.scope))
            for profile, expected in (("vector", 1), ("second", 0), ("vector", 1)):
                self.routes["embeddings"] = profile
                self.configure()
                hits = execute(self.store, "semantic", {"query": "sample"})["items"]
                self.assertEqual(len(hits), expected)

    def test_browser_admin_only(self):
        origin = "http://127.0.0.1:8877"
        url = f"/w/{self.org}/?project=main&view=ai"
        with TestClient(portal(self.directory, 8877), base_url=origin, headers={"Origin": origin}) as c:
            def login(name):
                c.post("/", data={"username": name, "password": "test-password"})
                c.post("/", data={"action": "switch", "key": self.org})
            form = dict(self.routes, action="ai_routes", mode="approved", budget="2")
            login("worker")
            self.assertNotIn("deepseek-flash", c.get(url).text)
            self.assertEqual(c.post(url, data=form).status_code, 403)
            login("owner")
            body = c.post(url, data=form)
            self.assertEqual(body.status_code, 200)
            self.assertIn("deepseek-flash", body.text)
            self.assertNotIn("fictional-key", body.text)
            self.assertEqual(self.resolve()["model"], "deepseek-flash")
            self.assertEqual(c.post(url, data=dict(form, embeddings="flash")).status_code, 403)

    def test_concurrent_budget_reservation(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        self.configure(budget="0.0015")
        barrier = Barrier(2)
        def reserve():
            cfg = self.resolve()
            barrier.wait(timeout=10)
            try:
                gateway.reserve(cfg, {"messages": [], "max_tokens": 500})
                return True
            except CoordinationError:
                return False
        with ThreadPoolExecutor(2) as pool:
            jobs = [pool.submit(reserve) for _ in range(2)]
            self.assertEqual(sorted(job.result() for job in jobs), [False, True])

    def test_missing_usage_and_failed_provider(self):
        self.configure()
        with patch.object(providers, "request_json", side_effect=OSError("test")):
            with self.assertRaises(OSError):
                gateway.send(self.resolve(), {"messages": []})
        with self.scope.connection() as db:
            status, cost = db.execute("SELECT status,estimated_usd FROM ai_usage").fetchone()
            self.assertEqual(status, "failed")
            self.assertGreater(cost, 0)
