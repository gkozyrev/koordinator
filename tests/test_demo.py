"""Exercise the quick start with a fresh workspace and the packaged UI."""
import tempfile
from pathlib import Path
from unittest.mock import patch

from starlette.testclient import TestClient

from koordinator.directory import Directory
from koordinator.local import main
from koordinator.portal import portal
from tests.pg_case import PostgresCase


class DemoTests(PostgresCase):
    def test_demo_survives_restart_and_serves_assets(self):
        with tempfile.TemporaryDirectory() as root:
            with patch("sys.argv", ["local.py", "--root", root, "demo"]), \
                 patch("getpass.getpass", side_effect=["demo-test-password", "review-test-password"]), \
                 patch("builtins.print"):
                main()

            directory = Directory(Path(root))
            keys = {org.title: key for key, org in directory.orgs.items()}
            self.assertEqual(set(keys), {"Studio", "Editorial"})
            origin = "http://127.0.0.1:8877"
            with TestClient(portal(directory, 8877), base_url=origin, headers={"Origin": origin}) as client:
                for asset in ("app.css", "app.js", "mark-accent.svg", "favicon.svg", "logo-light.svg",
                              "plex-latin.woff2", "plex-cyrillic.woff2", "plex-OFL.txt"):
                    response = client.get(f"/assets/{asset}")
                    self.assertEqual(response.status_code, 200)
                    self.assertTrue(response.content)
                    if asset.endswith(".woff2"):
                        self.assertTrue(response.content.startswith(b"wOF2"))
                    if asset.endswith(".svg"):
                        self.assertIn("image/svg+xml", response.headers["content-type"])
                        original = Path(__file__).resolve().parents[1] / "brand" / "relay" / asset
                        self.assertEqual(response.content, original.read_bytes())
                self.assertEqual(client.get("/assets/unknown.svg").status_code, 404)
                client.post("/", data={"username": "demo", "password": "demo-test-password"})
                page = client.post("/", data={"action": "switch", "key": keys["Studio"]})
                self.assertIn("font-src 'self'", page.headers["content-security-policy"])
                self.assertIn("pilot-1", page.text)
                self.assertIn("Workflows and knowledge", page.text)

    def test_intersection_to_searchable_decision(self):
        with tempfile.TemporaryDirectory() as root:
            with patch("sys.argv", ["local.py", "--root", root, "demo"]), \
                 patch("getpass.getpass", side_effect=["demo-test-password", "review-test-password"]), \
                 patch("builtins.print"):
                main()
            directory = Directory(Path(root))
            key = next(k for k, org in directory.orgs.items() if org.title == "Studio")
            db = directory.orgs[key].entries["pilot"]
            db.bind("review").claim("review", "offer", dict(
                summary="Предложение", areas=["pilot"], merge_requests=[], blocker=None,
            ))
            origin = "http://127.0.0.1:8877"
            url = f"/w/{key}/?project=pilot"
            with TestClient(portal(directory, 8877), base_url=origin, headers={"Origin": origin}) as client:
                client.post("/", data={"username": "demo", "password": "demo-test-password"})
                client.post("/", data={"action": "switch", "key": key})
                pairs = url + "&view=overlaps"
                self.assertEqual(client.get(pairs).text.count('class="comparison"'), 1)
                self.assertIn("#run-pilot-1", client.get(url + "&task=pilot-1").text)
                self.assertNotIn("#run-offer", client.get(url + "&task=offer").text)
                page = client.post(pairs, data=dict(action="ask", source="pilot-1", target="offer",
                                                     area="pilot", message="До какого дня?"))
                self.assertIn("До какого дня?", client.get(pairs).text)
                client.post(page.url, data=dict(action="close", question_id=page.url.params["question"],
                                                text="До пятницы <тест>"))
                decisions = url + "&view=decisions&q="
                self.assertIn("До пятницы &lt;тест&gt;", client.get(decisions + "ПЯТНИЦЫ").text)
                self.assertNotIn("До пятницы", client.get(decisions + "вторник").text)
                self.assertIn("До пятницы", client.get(pairs).text)
                self.assertNotIn("До какого дня?", client.get(url + "&view=questions").text)
