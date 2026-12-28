"""Language preference is scoped to the browser, independent of stored content."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from starlette.applications import Starlette
from starlette.routing import Route
from starlette.testclient import TestClient

from koordinator.dashboard import login_page
from koordinator.directory import Directory
from koordinator.i18n import localized, tr
from koordinator.local import main
from koordinator.portal import portal
from tests.pg_case import PostgresCase


class LanguageTests(unittest.TestCase):
    def test_browser_preference_is_not_global(self):
        async def login(request):
            return login_page()

        app = Starlette(routes=[Route("/", login)])

        with TestClient(localized(app)) as client:
            self.assertIn('<html lang="en">', client.get("/").text)
            client.cookies.set("koordinator_lang", "ru")
            self.assertIn("Войти", client.get("/").text)
            client.cookies.set("koordinator_lang", "unsupported")
            self.assertIn("Log in", client.get("/").text)


class DemoLanguageTests(PostgresCase):
    def test_russian_content_in_english_workspace(self):
        with tempfile.TemporaryDirectory() as root:
            with patch("sys.argv", ["local.py", "--root", root, "--lang", "ru", "demo"]), \
                 patch("getpass.getpass", side_effect=["demo-test-password", "review-test-password"]), \
                 patch("builtins.print"):
                main()
            self.assertEqual(tr("Studio"), "Studio")
            directory = Directory(Path(root))
            key = next(k for k, org in directory.orgs.items() if org.title == "Мастерская")
            origin = "http://127.0.0.1:8877"
            with TestClient(portal(directory, 8877), base_url=origin, headers={"Origin": origin}) as client:
                client.post("/", data={"username": "demo", "password": "demo-test-password"})
                page = client.post("/", data={"action": "switch", "key": key})
                self.assertIn("New task", page.text)
                self.assertIn("Мастерская · проверить результат", page.text)
                client.cookies.set("koordinator_lang", "ru")
                translated = client.get(page.url)
                self.assertIn("Новая задача", translated.text)
                self.assertIn("Мастерская · проверить результат", translated.text)
