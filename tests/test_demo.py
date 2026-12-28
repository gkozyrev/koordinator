"""Exercise the quick start with a fresh workspace and the packaged UI."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from starlette.testclient import TestClient

from koordinator.directory import Directory
from koordinator.local import main
from koordinator.portal import portal


class DemoTests(unittest.TestCase):
    def test_demo_survives_restart_and_serves_assets(self):
        with tempfile.TemporaryDirectory() as root:
            with patch("sys.argv", ["local.py", "--root", root, "demo"]), \
                 patch("getpass.getpass", side_effect=["demo-test-password", "review-test-password"]), \
                 patch("builtins.print"):
                main()

            directory = Directory(Path(root))
            keys = {org.title: key for key, org in directory.orgs.items()}
            self.assertEqual(set(keys), {"Мастерская", "Редакция"})
            origin = "http://127.0.0.1:8877"
            with TestClient(portal(directory, 8877), base_url=origin, headers={"Origin": origin}) as client:
                for asset in ("app.css", "app.js", "mark-accent.svg", "favicon.svg"):
                    response = client.get(f"/assets/{asset}")
                    self.assertEqual(response.status_code, 200)
                    self.assertTrue(response.content)
                    if asset.endswith(".svg"):
                        self.assertIn("image/svg+xml", response.headers["content-type"])
                        original = Path(__file__).resolve().parents[1] / "brand" / "relay" / asset
                        self.assertEqual(response.content, original.read_bytes())
                self.assertEqual(client.get("/assets/unknown.svg").status_code, 404)
                client.post("/", data={"username": "demo", "password": "demo-test-password"})
                page = client.post("/", data={"action": "switch", "key": keys["Мастерская"]})
                self.assertIn("pilot-1", page.text)
                self.assertIn("Процессы и знания", page.text)
