"""Read-only, project-bound feeds. Signed push and pull share an atomic ingestion path."""
import hashlib
import hmac
import re
import time
from datetime import datetime
from typing import Literal
from urllib.parse import urlsplit

import httpx
import psycopg
from pydantic import Field
from starlette.responses import Response

from koordinator.authorization import require
from koordinator.schemas import Login, Markdown, Title
from koordinator.store import CoordinationError
from .access import Access
from .commands import Command, Key, Page, Revision, command, describe
from .providers import settings, request_json
from .records import Sync


def link(value):
    if value:
        dest = urlsplit(value)
        require(dest.scheme == "https" and dest.hostname and not dest.username and not dest.password)
    return value


class Entry(Command):
    external_id: Title
    version: int = Field(gt=0, le=2**63-1)
    title: Title = ""
    body: Markdown = ""
    readers: list[Login]  # mapped by the trusted upstream, never by the querying user
    withdrawn: bool = False
    link: str | None = None
    tags: list[Login] = []


class Batch(Command):
    checkpoint: Title
    previous: Title = ""
    entries: list[Entry] = Field(max_length=100)


class Options(Command):
    mode: Literal["manual", "agent", "llm", "hybrid"] = "manual"
    interval_seconds: int = Field(default=0, ge=0, le=2147483647)


@command("connect", "Connect source", write=True)
class Connect(Options):
    """Connect a reference URL or operator-defined provider name. Zero interval means on demand."""
    title: Title
    adapter: Literal["reference", "json", "github", "webhook"]
    endpoint: str = Field(min_length=1, max_length=2048)

    def run(self, access):
        require(access.admin("sources"))
        if self.adapter == "reference":
            link(self.endpoint)
        else:
            require(re.fullmatch(r"[a-zA-Z0-9_-]+", self.endpoint))
            config = settings(access.db, "sources", self.endpoint)
            require(config.get("adapter") == self.adapter)
            require(self.mode not in ("llm", "hybrid") or config.get("model_allowed") is True)
        key = access.create("source", self.title)
        access.db.execute("""INSERT INTO memory_source(resource,adapter,endpoint,mode,interval_seconds)
                VALUES(?,?,?,?,?)""", (key, self.adapter, self.endpoint, self.mode, self.interval_seconds))
        return dict(resource=key, revision=1)


@command("configure_source", "Configure source", write=True)
class Configure(Options):
    """Pause or resume the feed and change classification and polling."""
    source: Key
    generation: Revision
    enabled: bool

    def run(self, access):
        require(access.admin("sources"))
        access.get(self.source, "share")
        current = source_row(access.db, self.source)
        if self.mode in ("llm", "hybrid"):
            require(settings(access.db, "sources", current["endpoint"]).get("model_allowed") is True)
        require(access.db.execute("""UPDATE memory_source SET enabled=?, mode=?, interval_seconds=?,
                     generation=generation+1, due=now(),status='new' WHERE resource=? AND generation=?""",
                                  (self.enabled, self.mode, self.interval_seconds, self.source, self.generation)).rowcount)
        access.audit("configure_source", self.source, enabled=self.enabled)
        return dict(generation=self.generation+1)


@command("sources", "Connected sources")
class Sources(Page):
    """List visible sources, last successful check and state."""
    def run(self, access):
        def items():
            for item in access.visible("source"):
                row = source_row(access.db, item["id"])
                data = describe(access, item)
                for k in ("enabled", "mode", "generation", "adapter", "interval_seconds", "status", "checked"):
                    data[k] = row[k]
                if row["adapter"] == "reference":
                    data["link"] = row["endpoint"]
                yield data
        return self.page(items())


def source_row(db, key):
    row = db.execute("""SELECT s.*,r.owner FROM memory_source s JOIN memory_resource r ON r.id=s.resource
                        WHERE s.resource=?""", (key,)).fetchone()
    require(row)
    return row


def configuration(db, row):
    config = settings(db, "sources", row["endpoint"])
    require(config.get("adapter") == row["adapter"] and row["enabled"])
    require(row["mode"] not in ("hybrid", "llm") or config.get("model_allowed") is True)
    return config


def receive(db, row, config, batch):
    key = row["resource"]
    access = Access(db, row["owner"])
    require(access.admin("sources") and access.get(key, "write"))
    require(batch.checkpoint)
    require(len({e.external_id for e in batch.entries}) == len(batch.entries))
    if row["adapter"] == "webhook":
        digest = hashlib.sha256(batch.model_dump_json().encode()).hexdigest()
        previous = db.execute("SELECT digest FROM memory_delivery WHERE source=? AND checkpoint=?",
                              (key, batch.checkpoint)).fetchone()
        if previous:
            require(previous[0] == digest, "Version conflict")
            return
        db.execute("INSERT INTO memory_delivery VALUES(?,?,?)", (key, batch.checkpoint, digest))
    require(batch.previous == row["checkpoint"], "Version conflict")
    ttl = int(config.get("acl_seconds", 300))
    require(ttl > 0)
    for entry in batch.entries:
        old = db.execute("""SELECT s.resource,latest,upstream_version,withdrawn FROM memory_stream s
                JOIN memory_origin o ON o.resource=s.resource WHERE context=? AND producer=? AND external_id=?""", (key, key, entry.external_id)).fetchone()
        require(not old or entry.version >= old["upstream_version"], "Version conflict")
        if entry.withdrawn:
            if old:
                db.execute("UPDATE memory_origin SET withdrawn=true,upstream_version=? WHERE resource=?",
                           (entry.version, old["resource"]))
            continue
        require(not old or not old["withdrawn"] or entry.version > old["upstream_version"], "Version conflict")
        command_data = entry.model_dump(exclude={"readers", "withdrawn", "link"})
        mode = row["mode"]
        if old and entry.version == old["latest"]:
            # An ACL refresh for an immutable version keeps the intake configuration.
            mode = db.execute("SELECT mode FROM memory_version WHERE resource=? AND version=?",
                              (old["resource"], old["latest"])).fetchone()[0]
        result = Sync(context=key, mode=mode, **command_data).ingest(access, key)
        db.execute("""INSERT INTO memory_origin VALUES(?,?,?,now()+?*interval '1 second',false,?,?)
                  ON CONFLICT(resource) DO UPDATE SET readers=excluded.readers,valid_until=excluded.valid_until,
                  withdrawn=false,link=excluded.link,upstream_version=excluded.upstream_version""",
                   (result["resource"], key, entry.readers, ttl, link(entry.link), entry.version))
    db.execute("""UPDATE memory_source SET checked=now(),status='ok',checkpoint=?,
              due=now()+interval_seconds*interval '1 second' WHERE resource=?""", (batch.checkpoint, key))
    access.audit("receive", key, adapter=row["adapter"])


def download(row, config):
    if row["adapter"] == "github":
        repo = config["repository"]
        require(re.fullmatch(r"[\w.-]+/[\w.-]+", repo))
        number = int(config["issue"])
        data = request_json(f"https://api.github.com/repos/{repo}/issues/{number}")
        updated = int(datetime.fromisoformat(data["updated_at"]).timestamp())
        return Batch(previous=row["checkpoint"], checkpoint=str(updated), entries=[
            Entry(external_id=str(number), title=data["title"], body=data["body"] or data["title"],
                  version=updated, readers=config["readers"], link=data["html_url"])])
    require(row["adapter"] == "json")
    return Batch.model_validate(request_json(config["url"], config.get("token")))


def pull(scope, key, actor=None):
    with scope.connection() as db:
        row = source_row(db, key)
        access = Access(db, actor or row["owner"])
        require(access.admin("sources") and access.get(key, "share") and row["adapter"] in ("github", "json"))
    try:
        with scope.connection() as db:
            config = configuration(db, row)
        batch = download(row, config)
        with scope.connection(write=True) as db:
            current = source_row(db, key)
            require(current["generation"] == row["generation"] and configuration(db, current) == config)
            if actor:
                access = Access(db, actor)
                require(access.admin("sources") and access.get(key, "share"))
            receive(db, current, config, batch)
        return dict(status="ok")
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, TypeError, OverflowError, psycopg.DataError, CoordinationError) as error:
        status = "unavailable"
        if isinstance(error, httpx.HTTPStatusError):
            status = {401: "revoked", 403: "revoked", 410: "removed"}.get(error.response.status_code, status)
        with scope.connection(write=True) as db:
            db.execute("""UPDATE memory_source SET status=?,due=now()+interval '60 seconds'
                          WHERE resource=? AND generation=? AND checkpoint=?""",
                       (status, key, row["generation"], row["checkpoint"]))
        return dict(status=status)


@command("refresh", "Refresh source", write=True)
class Refresh(Command):
    """Fetch an on-demand or scheduled source now."""
    source: Key

    def dispatch(self, store):
        return pull(store.path, self.source, store.user)


def poll(scope):
    with scope.connection(write=True) as db:
        due = db.execute("""UPDATE memory_source SET due=now()+interval '1 minute'
               WHERE resource=(SELECT resource FROM memory_source WHERE due<=now() AND enabled
               AND interval_seconds>0 AND adapter IN ('json','github') ORDER BY due LIMIT 1)
               RETURNING resource""").fetchone()
    if due:
        try:
            pull(scope, due[0])
        except CoordinationError:
            pass


def accept_hook(directory, parts, headers, raw):
    _, _, key, _, project, resource = parts
    try:
        scope = directory.orgs[key].entries[project].path
        with scope.connection(write=True) as db:
            row = source_row(db, resource)
            require(row["adapter"] == "webhook")
            config = configuration(db, row)
            stamp = headers[b"x-memory-time"]
            require(abs(time.time()-int(stamp)) <= 300 and config["secret"])
            message = b".".join((resource.encode(), stamp, raw))
            mac = hmac.new(config["secret"].encode(), message, hashlib.sha256).hexdigest()
            require(hmac.compare_digest(mac.encode(), headers[b"x-memory-signature"]))
            batch = Batch.model_validate_json(raw)
            receive(db, row, config, batch)
        return Response(status_code=204)
    except (CoordinationError, KeyError, ValueError, TypeError, OverflowError, psycopg.DataError):
        return Response(status_code=404)
