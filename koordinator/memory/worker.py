"""Lease one version at a time. Never hold the writer lock during classification."""
import re
from secrets import token_hex

import anyio
import httpx
from koordinator.store import CoordinationError
from psycopg import Error as DatabaseError

from .commands import PolicyChange, command
from koordinator.schemas import Title
from koordinator.authorization import require


@command("category", "Edit category", write=True)
class Category(PolicyChange):
    """Match literal keywords. A protected category keeps matches visible only to the author."""
    keywords: list[Title]
    protected: bool = False

    def run(self, access):
        require(access.admin("classification") and all(self.keywords))
        categories = access.policy["categories"] | {
            self.name: dict(keywords=self.keywords, protected=self.protected)}
        return self.apply(access, "categories", categories)


def lease(scope):
    with scope.connection(write=True) as db:
        row = db.execute("""UPDATE memory_version SET state='processing',attempts=attempts+1,
              available=now()+interval '5 minutes', lease=?
              WHERE (resource,version)=(SELECT resource,version FROM memory_version
                WHERE state IN ('pending','processing') AND available<=now()
                ORDER BY available LIMIT 1 FOR UPDATE SKIP LOCKED)
              RETURNING *""", (token_hex(16),)).fetchone()
        if row:
            policy = db.execute("SELECT revision,categories FROM memory_policy").fetchone()
            return dict(row, policy=policy[0], categories=policy[1])


def classify(job):
    from .providers import model_tags, vectors
    parts = [part for part in re.finditer(r"[^\n]+", job["body"]) if part.group().strip()]
    texts = [part.group() for part in parts]
    suggestions = model_tags(job["classifier"], texts, job["categories"]) if "classifier" in job else None
    embeddings = vectors(job["vectors"], texts) if "vectors" in job else None
    for pos, part in enumerate(parts):
        conflict = False
        body = part.group()
        tags = set(job["proposed"]) if job["mode"] in ("agent", "hybrid") else set()
        if suggestions:
            if job["mode"] == "hybrid":
                for tag in tags.symmetric_difference(suggestions[pos]):
                    if job["categories"].get(tag, {}).get("protected"):
                        conflict = True
            tags.update(suggestions[pos])
        tags.update(name for name, category in job["categories"].items()
                    if any(keyword.casefold() in body.casefold() for keyword in category["keywords"]))
        yield (pos, part.start(), part.end(), body, sorted(tags), embeddings[pos] if embeddings else None,
               job["vectors"]["vector_space"] if embeddings else None, conflict)


def check_sources(db, access, resource, source_version):
    from .sources import source_row, configuration
    # A local derivative cannot opt a restricted upstream feed into external processing.
    queue = [(resource, source_version)]
    seen = set()
    contexts = set()
    while queue:
        key, version = queue.pop()
        if (key, version) in seen:
            continue
        seen.add((key, version))
        contexts.add(access.resource(key)["parent"])
        if key != resource:
            require(access.version_allowed(key, version))
        source = db.execute("""SELECT source,valid_until>now() AND NOT withdrawn FROM memory_origin
                            WHERE resource=?""", (key,)).fetchone()
        if source:
            row = source_row(db, source[0])
            require(source[1] and row["status"] == "ok" and configuration(db, row).get("model_allowed") is True)
            if key == resource:
                require(access.admin("sources") and access.decision(source[0], "write"))
            else:
                access.get(key)
        else:
            item = access.get(key, "write" if key == resource else "read")
            require(item["owner"] == access.person or key != resource)
            if item["kind"] == "result":
                queue.extend((dep[0], dep[1]) for dep in db.execute(
                    "SELECT original,original_version FROM memory_dependency WHERE result=? AND version=?",
                    (key, version)))

    return sorted(contexts)


def prepare(scope, job):
    from .providers import settings
    if job["mode"] not in ("llm", "hybrid") and not job["embed"]:
        return
    from .access import Access
    with scope.connection() as db:
        require(db.execute("SELECT 1 FROM memory_version WHERE resource=? AND version=? AND lease=?",
                           (job["resource"], job["version"], job["lease"])).fetchone())
        access = Access(db, job["actor"])
        contexts = check_sources(db, access, job["resource"], job["version"])
        if job["mode"] in ("llm", "hybrid"):
            job["classifier"] = settings(db, "models", "classification", contexts)
        if job["embed"]:
            job["vectors"] = settings(db, "models", "embeddings", contexts)


def finish(scope, job, fragments):
    with scope.connection(write=True) as db:
        version = (job["resource"], job["version"])
        if not db.execute("SELECT 1 FROM memory_version WHERE resource=? AND version=? AND lease=?",
                          (*version, job["lease"])).fetchone():
            return
        if db.execute("SELECT revision FROM memory_policy").fetchone()[0] != job["policy"]:
            db.execute("""UPDATE memory_version SET state='pending',available=now(),lease=NULL,attempts=0
                          WHERE resource=? AND version=?""", version)
            return
        if not fragments:
            db.execute("""UPDATE memory_version SET state=CASE WHEN attempts>=3 THEN 'failed' ELSE 'pending' END,
                    available=now()+interval '30 seconds'*attempts,lease=NULL,failure=?
                    WHERE resource=? AND version=?""", (job.get("failure", "processing"), *version))
            return
        labels = set()
        conflict = False
        for fragment in fragments:
            effective = db.execute("""INSERT INTO memory_fragment
                    (resource,version,position,start_at,end_at,body,tags,embedding,embedding_model,conflict,classifier)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(resource,version,position)
                    DO UPDATE SET tags=excluded.tags,classifier=excluded.classifier,conflict=excluded.conflict,
                       embedding=excluded.embedding,embedding_model=excluded.embedding_model
                    RETURNING coalesce(manual,tags),conflict AND manual IS NULL""", (*version, *fragment, job["mode"])).fetchone()
            labels.update(effective[0])
            conflict |= effective[1]
        db.execute("UPDATE memory_resource SET labels=?,revision=revision+1 WHERE id=?",
                   (sorted(labels), job["resource"]))
        db.execute("UPDATE memory_version SET state='ready',lease=NULL,failure=NULL,labels=?,conflict=? WHERE resource=? AND version=?",
                   (sorted(labels), conflict, *version))


def process_one(scope):
    job = lease(scope)
    if not job:
        return False
    try:
        prepare(scope, job)
        fragments = list(classify(job))
    except CoordinationError:
        job["failure"] = "provider_or_access_unavailable"
        fragments = None
    except (ValueError, OSError, TypeError, IndexError, KeyError, OverflowError, httpx.InvalidURL, httpx.HTTPError):
        job["failure"] = "provider_failed"
        fragments = None
    finish(scope, job, fragments)
    return True


async def run_worker(directory):
    from .sources import poll
    while True:
        busy = False
        for org in tuple(directory.orgs.values()):
            for store in tuple(org.entries.values()):
                try:
                    await anyio.to_thread.run_sync(poll, store.path)
                    busy |= await anyio.to_thread.run_sync(process_one, store.path)
                except DatabaseError:
                    # A lost connection leaves either an untouched job or a recoverable lease.
                    continue
        await anyio.sleep(0.05 if busy else 3)
