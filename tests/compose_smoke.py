"""Run against the isolated CI portal. Read its startup log from stdin on first boot."""
import http.cookiejar
import os
import re
import sys
import urllib.parse
import urllib.request

origin = "http://127.0.0.1:8877"
client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def post(url, **fields):
    request = urllib.request.Request(url, urllib.parse.urlencode(fields).encode(), {"Origin": origin})
    with client.open(request, timeout=15) as response:
        return response.url, response.read().decode()


def check(mode):
    credentials = dict(username="owner", password=os.environ["SMOKE_PASSWORD"])
    if mode == "create":
        links = re.findall(r"Private setup link: (http://127\.0\.0\.1:8877/\?setup=[\w-]+)", sys.stdin.read())
        assert links, "First-run link missing"
        with client.open(origin, timeout=10) as response:
            assert b'Create your workspace' not in response.read()
        url, _ = post(links[-1], action="setup", title="CI Studio", **credentials)
    else:
        _, page = post(origin + "/", **credentials)
        assert "CI Studio" in page
        key = re.search(r'name="key"[^>]*value="([a-f0-9]{32})"', page)
        assert key, "Missing organization after restart"
        url, _ = post(origin + "/", action="switch", key=key[1])
    assert re.fullmatch(r"/w/[a-f0-9]{32}/\?project=main", url.removeprefix(origin)), "Project did not open"





def check_connection():
    import json
    from pathlib import Path
    import subprocess
    import tempfile

    _, page = post(origin + "/", username="owner", password=os.environ["SMOKE_PASSWORD"])
    key = re.search(r'name="key"[^>]*value="([a-f0-9]{32})"', page)[1]
    post(origin + "/", action="switch", key=key)
    memory = f"{origin}/w/{key}/?project=main&view=memory"
    _, created = post(memory, action="memory", operation="create_context", title="Upgrade check")
    assert "Upgrade check" in created, "Private context unavailable"
    url = f"{origin}/w/{key}/connect?project=main"
    _, private = post(url, action="create", client="codex", days="7")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "connection.json"
        path.write_text(private)
        messages = [
            dict(jsonrpc="2.0", id=1, method="initialize", params=dict(
                protocolVersion="2025-03-26", capabilities={}, clientInfo=dict(name="smoke", version="1"))),
            dict(jsonrpc="2.0", method="notifications/initialized"),
            dict(jsonrpc="2.0", id=2, method="tools/call",
                 params=dict(name="project_overview", arguments=dict(project="main")))]
        result = subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / "install/connect.py"),
                                 "--stdio", str(path)], text=True, capture_output=True, check=True, timeout=30,
                                input="".join(json.dumps(msg)+"\n" for msg in messages))
        init, overview = map(json.loads, result.stdout.splitlines())
        assert "serverInfo" in init["result"]
        assert not overview["result"].get("isError")
        post(url, action="revoke", agent=json.loads(private)["agent"])


if __name__ == "__main__":
    if sys.argv[1] == "connect":
        check_connection()
    else:
        check(sys.argv[1])
