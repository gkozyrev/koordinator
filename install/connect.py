"""Install a private Koordinator connection or relay MCP stdio to loopback."""
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit


def forward(config, message):
    endpoint = urlsplit(config["url"])
    conn = http.client.HTTPConnection("127.0.0.1", endpoint.port, timeout=90)
    try:
        conn.request("POST", endpoint.path, json.dumps(message), {
            "Authorization": "Bearer " + config["token"],
            "Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
        response = conn.getresponse()
        if response.status not in (200, 202):
            raise ValueError("Check your connection or issue a new credential.")
        body = response.read()
        return json.loads(body) if body else None
    finally:
        conn.close()


def relay(config):
    for line in sys.stdin:
        message = json.loads(line)
        try:
            result = forward(config, message)
        except (ValueError, OSError, http.client.HTTPException):
            result = dict(jsonrpc="2.0", id=message.get("id"), error={
                "code": -32000, "message": "Koordinator unavailable. Check the tunnel and credential expiry."})
        if "id" in message and result is not None:
            print(json.dumps(result), flush=True)


def cursor(name, command):
    path = Path.home() / ".cursor" / "mcp.json"
    path.parent.mkdir(mode=0o700, exist_ok=True)
    data = json.loads(path.read_text()) if path.exists() else {}
    data.setdefault("mcpServers", {})[name] = dict(command=command[0], args=command[1:])
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as out:
        json.dump(data, out, indent=2)
    os.replace(out.name, path)


def install(source, config):
    client = config["client"]
    if client not in ("codex", "claude", "cursor"):
        sys.exit("Choose Codex, Claude Code or Cursor.")
    name = "koordinator-" + config["agent"]
    folder = Path.home() / ".koordinator" / name
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    script = folder / "connect.py"
    credential = folder / "connection.json"
    command = [sys.executable, str(script), "--stdio", str(credential)]
    source.chmod(0o600)
    shutil.copyfile(__file__, script)
    shutil.copyfile(source, credential)
    if client == "cursor":
        cursor(name, command)
    elif client == "codex":
        subprocess.run(["codex", "mcp", "add", name, "--", *command], check=True)
    else:
        subprocess.run(["claude", "mcp", "add", "--scope", "user", name, "--", *command], check=True)
    if source.name == config["agent"] + ".json" and source.resolve() != credential.resolve():
        source.unlink()
    print("Connected", name, "for", config["project"], "— reopen the client with the portal tunnel active.")


def main():
    os.umask(0o077)
    source = Path(sys.argv[-1])
    config = json.loads(source.read_text())
    if not (re.fullmatch(r"http://127\.0\.0\.1:[0-9]{1,5}/w/[a-f0-9]{32}/mcp", config["url"])
            and re.fullmatch(r"[a-f0-9]{64}", config["token"])
            and re.fullmatch(r"(codex|claude|cursor|other)-[a-f0-9]{20}", config["agent"])
            and re.fullmatch(r"[a-z][a-z0-9-]{0,62}", config["project"])):
        sys.exit("Invalid connection file.")
    if sys.argv[1] == "--stdio":
        relay(config)
    else:
        install(source, config)


if __name__ == "__main__":
    main()
