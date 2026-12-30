import tempfile
from pathlib import Path

from starlette.testclient import TestClient

from koordinator.directory import Directory
from koordinator.portal import portal
from tests.pg_case import PostgresCase


class SetupTests(PostgresCase):
    def test_private_setup_and_restart(self):
        origin = "http://127.0.0.1:8877"
        link = "/?setup=test-link"
        credentials = dict(username="owner", password="test-only-password")
        form = dict(action="setup", title="Example", **credentials)
        with tempfile.TemporaryDirectory() as root:
            directory = Directory(Path(root))
            app = portal(directory, 8877, setup="test-link")
            with TestClient(app, base_url=origin, headers={"Origin": origin}) as client:
                self.assertNotIn("Create your workspace", client.get("/").text)
                setup = client.get(link)
                self.assertIn("Create your workspace", setup.text)
                self.assertEqual(setup.headers["Referrer-Policy"], "strict-origin")
                self.assertIn('class="login-logo"', setup.text)
                self.assertEqual(client.post("/?setup=wrong", data=form).status_code, 409)
                self.assertEqual(client.post(link, data=form, headers={"Origin": "https://example.org"}).status_code, 403)
                self.assertEqual(client.post(link, data=dict(form, password="short")).status_code, 422)
                self.assertTrue(directory.needs_setup())
                response = client.post(link, data=form)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.url.params["project"], "main")
                self.assertEqual(client.post(link, data=form).status_code, 409)

            reopened = Directory(Path(root))
            key, = reopened.orgs
            self.assertTrue(reopened.server_admin("owner"))
            self.assertTrue(reopened.admin(key, "owner"))
            self.assertEqual(list(reopened.orgs[key].visible("owner")), ["main"])
            app = portal(reopened, 8877, setup="test-link")
            with TestClient(app, base_url=origin, headers={"Origin": origin}) as client:
                self.assertEqual(client.post(link, data=form).status_code, 409)
                self.assertIn("Example", client.post("/", data=credentials).text)
