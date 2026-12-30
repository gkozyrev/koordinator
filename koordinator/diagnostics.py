"""Count authenticated MCP exchanges without retaining payloads or credentials."""
import json
import logging
from contextvars import ContextVar

import anyio
import psycopg

exchange = ContextVar("mcp_exchange", default=None)


def authenticated(login):
    current = exchange.get()
    if current is not None:
        current["login"] = login


def record(org, login, error):
    with org.path.connection(write=True) as db:
        db.execute("""INSERT INTO mcp_activity AS a(org,login,last_seen,requests,failures,last_error,failed_at)
            VALUES (?,?,now(),1,?,?,CASE WHEN ? THEN now() END)
            ON CONFLICT(org,login) DO UPDATE SET last_seen=greatest(now(),a.last_seen),
            requests=a.requests+1,failures=a.failures+excluded.failures,
            last_error=coalesce(excluded.last_error,a.last_error),
            failed_at=coalesce(excluded.failed_at,a.failed_at)""",
            (org.key, login, int(bool(error)), error, bool(error)))


async def observe(org, service, scope, receive, send):
    state = {}
    handle = exchange.set(state)
    status = 500
    error = None
    body = bytearray()

    async def forward(message):
        nonlocal status, error
        if message["type"] == "http.response.start":
            status = message["status"]
        if message["type"] == "http.response.body" and len(body) <= 65536:
            part = message.get("body", b"")
            body.extend(part[:65537-len(body)])
            if not message.get("more_body") and 0 < len(body) <= 65536:
                try:
                    data = json.loads(body)
                except (ValueError, RecursionError):
                    data = None
                if isinstance(data, dict):
                    result = data.get("result")
                    if "error" in data or (isinstance(result, dict) and result.get("isError") is True):
                        error = "MCP"
        await send(message)

    try:
        await service(scope, receive, forward)
    finally:
        exchange.reset(handle)
        if "login" in state:
            try:
                await anyio.to_thread.run_sync(record, org, state["login"],
                                               f"HTTP {status}" if status >= 400 else error)
            except psycopg.Error:
                logging.getLogger(__name__).warning("MCP activity could not be saved")
