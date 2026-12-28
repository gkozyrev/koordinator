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


if __name__ == "__main__":
    check(sys.argv[1])
