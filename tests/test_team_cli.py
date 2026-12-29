"""Offline checks for request construction. No subprocess, network or database."""
import argparse
import json
import os
import unittest
from unittest.mock import patch

from koordinator import team_cli


class TeamCommands(unittest.TestCase):
    @patch.dict(os.environ, KOORDINATOR_ORG="f"*32, KOORDINATOR_TOKEN="synthetic")
    @patch("koordinator.team_cli.http.client.HTTPConnection")
    def test_request(self, connection):
        parser = argparse.ArgumentParser()
        team_cli.configure(parser.add_subparsers(dest="command"))
        args = parser.parse_args(["team", "main", "invite_member", "--role", "worker"])
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"result":{"structuredContent":{"delivery":"link"}}}'
        with patch("builtins.print") as output:
            team_cli.run(args)
        connection.assert_called_once_with("127.0.0.1", 8877, timeout=30)
        method, path, body, headers = connection.return_value.request.call_args.args
        self.assertEqual(method, "POST")
        self.assertEqual(path, "/w/"+"f"*32+"/mcp")
        self.assertEqual(headers["Authorization"], "Bearer synthetic")
        self.assertNotIn("synthetic", body)
        self.assertEqual(json.loads(body)["params"], {"name": "invite_member",
                                                       "arguments": {"project": "main", "role": "worker"}})
        self.assertEqual(json.loads(output.call_args.args[0]), {"delivery": "link"})
        self.assertEqual(parser.parse_args(["team", "main"]).tool, "team_capabilities")
        response.status = 403
        with self.assertRaisesRegex(ValueError, "403"):
            team_cli.run(args)
