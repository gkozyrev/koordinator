"""Derived documents, searchable fragments and attributed, access-filtered connections."""
from collections import deque
from secrets import token_hex
from typing import Literal

from pydantic import Field

from koordinator.authorization import require
from koordinator.schemas import Login, Title
from .commands import Command, Page, Key, Revision, command
from .records import Sync


@command("save_result", "Save derived document", write=True)
class Result(Sync):
    """Save a document with dependencies. release is explicit permission to share an authored excerpt."""
    originals: list[Key] = Field(min_length=1, max_length=100)
    release: bool = False
    basis: Title = ""

    def run(self, access):
        require(access.get(self.context, "write")["kind"] == "context")
        require(not self.release or (self.basis and not self.private))
        sources = {}
        for key in set(self.originals):
            item = access.get(key, "share" if self.release else "read")
            require(item["kind"] in {"record", "result"})
            if self.release:
                # A publication cannot override an upstream feed or another publication.
                require(item["kind"] == "record" and access.get(item["parent"])["kind"] == "context")
                require(not any(access.policy["categories"].get(t, {}).get("protected") for t in item["labels"]))
            row = access.db.execute("""SELECT latest FROM memory_stream s JOIN memory_version v
                        ON s.resource=v.resource AND s.latest=v.version WHERE s.resource=? AND state='ready' AND NOT v.conflict""",
                                    (key,)).fetchone()
            require(row)
            sources[key] = row[0]
        created = self.ingest(access, "result:"+access.person, kind="result")
        result = created["resource"]
        if created["duplicate"]:
            existing = access.db.execute("""SELECT original,original_version,released FROM memory_dependency
                                            WHERE result=? AND version=?""", (result, self.version))
            require(set(existing) == {(k, v, self.release) for k, v in sources.items()}, "Version conflict")
            return created
        for key, version in sources.items():
            cycle = access.db.execute("""WITH RECURSIVE ancestors(id) AS (
                        SELECT ?::text UNION SELECT d.original FROM ancestors a JOIN memory_dependency d
                        ON d.result=a.id JOIN memory_stream s ON s.resource=d.result AND s.latest=d.version)
                        SELECT 1 FROM ancestors WHERE id=?""", (key, result)).fetchone()
            require(not cycle)
            access.db.execute("INSERT INTO memory_dependency VALUES(?,?,?,?,?)",
                              (result, self.version, key, version, self.release))
        access.audit("derive", result, release=self.release, basis=self.basis, version=self.version)
        return created


@command("search", "Search memory")
class Search(Page):
    """Search authorized latest fragments. An empty query lists indexed fragments."""
    query: Title = ""
    tag: Login | None = None
    context: Key | None = None

    def run(self, access):
        allowed = [r["id"] for kind in ("record", "result") for r in access.visible(kind)
                   if self.context in (None, r["parent"])]
        if not allowed:
            return self.page([])
        rows = access.db.execute("""SELECT f.resource,f.version,f.position,f.body,coalesce(f.manual,f.tags) AS tags,
              r.title,r.parent AS context,v.received,ts_rank(f.terms,query) AS rank
              FROM memory_fragment f JOIN memory_resource r ON f.resource=r.id
              JOIN memory_stream s ON f.resource=s.resource AND s.latest=f.version
              JOIN memory_version v ON f.resource=v.resource AND f.version=v.version,
              websearch_to_tsquery('simple',?) query
              WHERE f.resource=ANY(?) AND v.state='ready' AND (?='' OR f.terms @@ query)
              AND (?::text IS NULL OR ?=ANY(coalesce(f.manual,f.tags)))
              ORDER BY rank DESC,v.received DESC,f.resource,f.position LIMIT ? OFFSET ?""",
              (self.query, allowed, self.query, self.tag, self.tag, self.limit+1, self.offset)).fetchall()
        return dict(items=[dict(r) for r in rows[:self.limit]],
                    next=self.offset+self.limit if len(rows)>self.limit else None)


@command("correct_tags", "Correct fragment tags", write=True)
class Correct(Command):
    """Replace labels for a fragment of the current version. Corrections persist across reprocessing."""
    resource: Key
    revision: Revision
    position: int = Field(ge=0)
    tags: list[Login]

    def run(self, access):
        item = access.get(self.resource, "share")
        require(item["revision"] == self.revision)
        row = access.db.execute("""UPDATE memory_fragment f SET manual=? FROM memory_stream s
              WHERE s.resource=f.resource AND s.latest=f.version AND f.resource=? AND position=?
              RETURNING f.version""", (self.tags, self.resource, self.position)).fetchone()
        require(row)
        labels = {tag for tags, in access.db.execute("""SELECT coalesce(manual,tags) FROM memory_fragment
                  WHERE resource=? AND version=?""", (self.resource, row[0])) for tag in tags}
        removed = set(item["labels"])-labels
        if any(access.policy["categories"].get(t, {}).get("protected") or
               any(r["category"] == t for r in access.policy["rules"]) for t in removed):
            require(access.admin("classification"))
        access.db.execute("UPDATE memory_resource SET labels=?,revision=revision+1 WHERE id=?",
                          (sorted(labels), self.resource))
        access.db.execute("""UPDATE memory_version v SET labels=?,conflict=EXISTS(
                          SELECT 1 FROM memory_fragment f WHERE f.resource=v.resource AND f.version=v.version
                          AND f.conflict AND f.manual IS NULL) WHERE resource=? AND version=?""",
                          (sorted(labels), self.resource, row[0]))
        access.audit("correct_tags", self.resource, position=self.position)
        return dict(revision=self.revision+1)


@command("link", "Connect materials", write=True)
class Link(Command):
    """Add or revise a typed edge. The evidence and both endpoints must be visible."""
    left: Key
    right: Key
    evidence: Key
    relation: Login
    state: Literal["proposed", "confirmed", "rejected"] = "proposed"
    edge: Key | None = None
    revision: Revision | None = None

    def run(self, access):
        require(self.left != self.right)
        for key in (self.left, self.right, self.evidence):
            access.get(key, "write")
        values = (self.left, self.right, self.relation, self.evidence, self.state, access.actor.login)
        if self.edge:
            old = access.db.execute("SELECT * FROM memory_edge WHERE id=?", (self.edge,)).fetchone()
            require(old and old["owner"] == access.person and old["revision"] == self.revision)
            for column in ("left_id", "right_id", "evidence"):
                access.get(old[column], "write")
            access.db.execute("""UPDATE memory_edge SET left_id=?,right_id=?,relation=?,evidence=?,
                              state=?,actor=?,revision=revision+1 WHERE id=?""", (*values, self.edge))
            key = self.edge
        else:
            key = token_hex(16)
            access.db.execute("""INSERT INTO memory_edge(left_id,right_id,relation,evidence,state,actor,id,owner)
                              VALUES(?,?,?,?,?,?,?,?)""", (*values, key, access.person))
        access.audit("link", self.left, state=self.state)
        return dict(edge=key, revision=(self.revision+1 if self.edge else 1))


@command("graph", "Explore connections")
class Graph(Page):
    """Traverse visible edges in either direction, returning a path from the starting resource."""
    resource: Key
    depth: int = Field(default=1, ge=1, le=50)

    def edges(self, access):
        access.get(self.resource)
        queue = deque([[self.resource]])
        seen = {self.resource}
        visited = set()
        while queue:
            path = queue.popleft()
            if len(path)>self.depth:
                continue
            key = path[-1]
            for row in access.db.execute("""SELECT * FROM memory_edge WHERE (left_id=? OR right_id=?)
                           AND state <> 'rejected' ORDER BY id""", (key, key)):
                other = row["right_id"] if key == row["left_id"] else row["left_id"]
                if row["id"] in visited or not access.decision(other) or not access.decision(row["evidence"]):
                    continue
                visited.add(row["id"])
                yield dict(row, path=path+[other], title=access.resource(other)["title"])
                if other not in seen:
                    seen.add(other)
                    queue.append(path+[other])

    def run(self, access):
        return self.page(self.edges(access))


@command("versions", "Version history")
class Versions(Page):
    """Return authorized versions of a document, including the original timestamp and classification."""
    resource: Key

    def run(self, access):
        access.get(self.resource)
        rows = access.db.execute("""SELECT version,received,event_time,state,original_title,labels,body,actor
                     FROM memory_version WHERE resource=? ORDER BY version DESC""", (self.resource,))
        return self.page(dict(row) for row in rows if access.version_allowed(self.resource, row["version"]))


@command("semantic", "Search by meaning")
class Semantic(Page):
    """Send only the search phrase to the configured embedding provider. Compare authorized vectors locally."""
    query: Title

    def dispatch(self, store):
        import httpx
        from .access import Access
        from .providers import settings, vectors
        from koordinator.store import CoordinationError
        with store.connection() as db:
            access = Access(db, store.user)
            require(self.query and (access.delegated("read") or any("read" in g for g in access.grants.values())))
            config = settings(db, "models", "embeddings")
        try:
            vector = vectors(config, [self.query])[0]
        except (ValueError, TypeError, KeyError, httpx.HTTPError, httpx.InvalidURL, IndexError, OverflowError):
            raise CoordinationError("Embedding provider unavailable") from None
        # The provider round trip may outlive a delegation. Start a fresh read snapshot.
        with store.connection() as db:
            access = Access(db, store.user)
            require(settings(db, "models", "embeddings") == config)
            return self.rank(access, config, vector)

    def rank(self, access, config, vector):
        allowed = [r["id"] for kind in ("record", "result") for r in access.visible(kind)]
        rows = access.db.execute("""SELECT f.resource,f.version,f.position,f.body,f.embedding
              FROM memory_fragment f JOIN memory_stream s ON f.resource=s.resource AND f.version=s.latest
              JOIN memory_version v ON v.resource=f.resource AND v.version=f.version
              WHERE f.resource=ANY(?) AND f.embedding_model=? AND v.state='ready'
              ORDER BY f.resource,f.position""", (allowed, config["vector_space"]))
        ranked = []
        for record in rows:
            item = dict(record)
            embedding = item.pop("embedding")
            if len(embedding) == len(vector):
                item["score"] = sum(a*b for a,b in zip(vector, embedding))
                ranked.append(item)
        return self.page(sorted(ranked, key=lambda x: -x["score"]))


class OrganizationSearch(Page):
    """Page across projects in project-name order and by rank within each project."""
    query: Title = ""
    tag: Login | None = None

    def run(self, organization, actor):
        from .access import Access, resolve
        # A single read snapshot avoids joining responses from different policy revisions.
        with organization.path.connection() as db:
            def hits():
                for project, workspace in sorted(organization.entries.items()):
                    workspace.path.select(db)
                    if "read" not in resolve(db, actor).permissions:
                        continue
                    access = Access(db, actor)
                    offset = 0
                    while offset is not None:
                        page = Search(query=self.query, tag=self.tag, offset=offset, limit=100).run(access)
                        for row in page["items"]:
                            yield dict(row, project=project)
                        offset = page["next"]
            return self.page(hits())
