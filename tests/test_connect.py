import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from install import connect


class ClientSetup(unittest.TestCase):
    def test_credentials_stay_out_of_client_settings(self):
        with tempfile.TemporaryDirectory() as root, patch.object(Path, "home", return_value=Path(root)), \
                patch.object(connect.subprocess, "run") as run:
            settings = Path(root) / ".cursor/mcp.json"
            settings.parent.mkdir()
            settings.write_text('{"mcpServers":{"existing":{}}}')
            for client in ("cursor", "codex", "claude"):
                name = client + "-" + "1"*20
                source = Path(root) / (name + ".json")
                config = dict(agent=name, project="main", client=client, token="test-private-data")
                source.write_text(json.dumps(config))
                connect.install(source, config)
                self.assertFalse(source.exists())
                folder = Path(root) / ".koordinator" / ("koordinator-" + name)
                self.assertEqual(json.loads((folder / "connection.json").read_text()), config)
                self.assertTrue((folder / "connect.py").is_file())
            self.assertIn("existing", json.loads(settings.read_text())["mcpServers"])
            self.assertNotIn(config["token"], settings.read_text() + str(run.call_args_list))
            self.assertEqual(run.call_count, 2)
