"""Team commands use the same local MCP endpoint and authorization as the AI client."""
import http.client
import json
import os
import re

from koordinator.team import TOOLS


def configure(commands):
    cli = commands.add_parser("team", help="Team operations via the connected agent's MCP permissions")
    cli.add_argument("--org", default=os.getenv("KOORDINATOR_ORG"), help="Organization key from the MCP URL")
    cli.add_argument("project")
    cli.add_argument("tool", nargs="?", default="team_capabilities",
                     choices=["team_capabilities", *(tool for group in TOOLS.values() for tool in group)])
    cli.add_argument("--role", choices=["viewer", "worker", "lead"])
    cli.add_argument("--email")
    cli.add_argument("--request-id", type=int)
    cli.add_argument("--invitation-id", type=int)
    cli.add_argument("--port", type=int, default=8877)


def run(args):
    token = os.getenv("KOORDINATOR_TOKEN")
    if not token or not args.org or not re.fullmatch("[0-9a-f]{32}", args.org):
        raise ValueError("Provide the organization key and configure KOORDINATOR_TOKEN privately.")
    params = {key: value for key, value in vars(args).items()
              if key in ("project", "role", "email", "request_id", "invitation_id") and value is not None}
    connection = http.client.HTTPConnection("127.0.0.1", args.port, timeout=30)
    try:
        body = json.dumps(dict(jsonrpc="2.0", id=1, method="tools/call", params=dict(name=args.tool, arguments=params)))
        connection.request("POST", f"/w/{args.org}/mcp", body,
                           {"Authorization": "Bearer " + token, "Content-Type": "application/json",
                            "Accept": "application/json, text/event-stream"})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"Team access failed (HTTP {response.status}). Check the tunnel and credentials.")
        result = json.loads(response.read()).get("result", {})
    except (OSError, http.client.HTTPException):
        raise ValueError("Cannot reach the local MCP endpoint. Check the tunnel.") from None
    finally:
        connection.close()
    if result.get("isError") or "structuredContent" not in result:
        raise ValueError("Operation failed. Check team_capabilities and the supplied arguments.")
    print(json.dumps(result["structuredContent"], ensure_ascii=False))
