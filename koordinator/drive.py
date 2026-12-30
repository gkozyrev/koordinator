"""Project files and version-pinned task attachments."""
from hashlib import sha256
from io import BytesIO
import json
from uuid import uuid4

from koordinator.authorization import require
from koordinator.storage import Storage
from koordinator.store import timestamp
from koordinator.file_access import authorize, check, origins, personal
from koordinator.workspace import event


def validate(path):
    require(isinstance(path, str) and all(part.strip() and part not in (".", "..") for part in path.split("/"))
            and "\\" not in path and path.isprintable() and len(path.encode()) <= 2000, "Invalid file path")
    return path


def record(db, user, path, storage, key, size, origin):
    identifier = uuid4().hex
    db.execute("""INSERT INTO drive_version(id,path,version,backend,object_key,size,author,created,origin)
                  SELECT ?,?,coalesce(max(version),0)+1,?,?,?,?,?,? FROM drive_version WHERE path=? AND origin=?""",
               (identifier, path, storage.backend, key, size, user, timestamp(), origin, path, origin))
    db.execute("INSERT INTO drive_index(file_id) VALUES(?)", (identifier,))
    return identifier


def attachment_file(db, actor, task, name, content):
    storage = Storage(db.scope)
    key = storage.put(BytesIO(content))
    return record(db, actor, f"Tasks/{task}/{name}", storage, key, len(content), "task:" + task)


def attachment_version(store, task, identifier):
    with store.connection() as db:
        authorize(db, store.user)
        row = db.execute("SELECT drive_id FROM task_attachment WHERE task_id=? AND id=?", (task, identifier)).fetchone()
        require(row)
        return row[0]


def lookup(store, identifier):
    with store.connection() as db:
        authorize(db, store.user)
        row = db.execute("SELECT * FROM drive_version WHERE id=?", (identifier,)).fetchone()
        require(row)
        check(db, store.user, row["origin"])
        return dict(row)


PAGE_SIZE = 50


def catalog(store, query="", offset=0, *, focus=""):
    query = query.lstrip("#")
    with store.connection() as db:
        allowed = origins(db, store.user)
        scopes = list(allowed)
        totals = dict(db.execute("""SELECT backend,sum(size)::bigint FROM drive_version
                                  WHERE origin=ANY(?) GROUP BY backend""", (scopes,)))
        inherited = [k for k, (title, labels) in allowed.items()
                     if query and query.casefold() in " ".join([title, *labels]).casefold()]
        rows = db.execute("""WITH matches AS (
            SELECT DISTINCT v.path,v.origin FROM drive_version v JOIN drive_index i ON i.file_id=v.id
            WHERE v.origin=ANY(?) AND (?='' OR v.id=?) AND (strpos(lower(v.path || ' ' || v.author || ' ' || split_part(v.origin,':',1)),lower(?))>0
                OR v.origin=ANY(?) OR i.terms @@ plainto_tsquery('simple',?)
                OR strpos(lower(array_to_string(i.tags,' ') || ' ' || i.description),lower(?))>0)
            ORDER BY v.path,v.origin LIMIT ? OFFSET ?)
            SELECT v.*,a.task_id,i.description,i.tags,i.structure,i.state FROM matches m
            JOIN drive_version v USING(path,origin) JOIN drive_index i ON i.file_id=v.id
            LEFT JOIN task_attachment a ON a.drive_id=v.id WHERE (?='' OR v.id=?) ORDER BY v.path,v.origin,v.version DESC""",
            (scopes, focus, focus, query, inherited, query, query, PAGE_SIZE + 1, offset, focus, focus))
        items = []
        groups = set()
        for row in rows:
            groups.add((row["path"], row["origin"]))
            if len(groups) > PAGE_SIZE:
                break
            title, tags = allowed[row["origin"]]
            items.append(dict(row) | {"source": title, "inherited": tags})
        return items, totals, len(groups) > PAGE_SIZE


def upload(store, path, source, size, origin=None):
    origin = origin or personal(store.user)
    validate(path)
    with store.connection(write=True) as db:
        check(db, store.user, origin, write=True)
    storage = Storage(store.path)
    key = storage.put(source)
    with store.connection(write=True) as db:
        check(db, store.user, origin, write=True)
        return record(db, store.user, path, storage, key, size, origin)


def prepare(store, path, size, origin=None):
    origin = origin or personal(store.user)
    validate(path)
    require(0 <= size <= 2**63-1)
    with store.connection(write=True) as db:
        check(db, store.user, origin, write=True)
        storage = Storage(store.path)
        if not storage.remote or not storage.direct or size > 5 * 1024**3:
            return {}
        key = storage.key()
        url = storage.upload(key, size)
        db.execute("INSERT INTO drive_upload VALUES(?,?,?,?,?,?)", (key, storage.backend, path, size, store.user, origin))
        return {"key": key, "url": url}


def finish(store, key):
    with store.connection() as db:
        authorize(db, store.user)
        row = db.execute("SELECT backend,path,size,origin FROM drive_upload WHERE object_key=? AND author=?",
                         (key, store.user)).fetchone()
        require(row)
        backend, path, size, origin = row
        check(db, store.user, origin, write=True)
    storage = Storage(store.path, backend)
    storage.verify(key, size)
    with store.connection(write=True) as db:
        check(db, store.user, origin, write=True)
        require(db.execute("DELETE FROM drive_upload WHERE object_key=? AND author=? RETURNING object_key",
                           (key, store.user)).fetchone())
        return record(db, store.user, path, storage, key, size, origin)


class CheckedReader:
    """Hash a migration as the target consumes it, including multipart uploads."""

    def __init__(self, source):
        self.source = source
        self.digest = sha256()
        self.size = 0

    def read(self, size=-1):
        block = self.source.read(size)
        self.digest.update(block)
        self.size += len(block)
        return block


def checksum(stream):
    digest = sha256()
    while block := stream.read(1024 * 1024):
        digest.update(block)
    return digest.digest()


def migrate(scope, target=None):
    """Offline, restartable. Keep source objects for rollback."""
    dest = Storage(scope, target)
    with scope.connection() as db:
        legacy = db.execute("SELECT task_id,id FROM task_attachment WHERE content IS NOT NULL ORDER BY position").fetchall()
        moves = db.execute("SELECT id FROM drive_version WHERE backend<>?", (dest.backend,)).fetchall() if target else []
    count = 0
    for task, identifier in legacy:
        with scope.connection(write=True) as db:
            row = db.execute("SELECT name,media_type,content FROM task_attachment WHERE task_id=? AND id=?",
                             (task, identifier)).fetchone()
            name, media, content = row
            if content is None:
                continue
            require(sha256(json.dumps([name, media]).encode()+b"\0"+content).hexdigest() == identifier,
                    "Attachment checksum mismatch")
            key = dest.put(BytesIO(content))
            with dest.read(key) as stream:
                require(checksum(stream) == sha256(content).digest(), "Copy verification failed")
            ref = record(db, "operator", f"Tasks/{task}/{name}", dest, key, len(content), "task:" + task)
            db.execute("UPDATE task_attachment SET drive_id=?,content=NULL WHERE task_id=? AND id=?",
                       (ref, task, identifier))
            count += 1
    for (identifier,) in moves:
        with scope.connection(write=True) as db:
            backend, old, size = db.execute(
                "SELECT backend,object_key,size FROM drive_version WHERE id=?", (identifier,)).fetchone()
            if backend == dest.backend:
                continue
            source = Storage(scope, backend)
            with source.read(old) as stream:
                reader = CheckedReader(stream)
                key = dest.put(reader)
            with dest.read(key) as copy:
                require(reader.size == size and reader.digest.digest() == checksum(copy), "Copy verification failed")
            db.execute("UPDATE drive_version SET backend=?,object_key=? WHERE id=?", (dest.backend, key, identifier))
            event(db, "operator", "storage", identifier, dest.backend)
            count += 1
    return count


def read_index(store, identifier):
    with store.connection() as db:
        item = db.execute("""SELECT v.*,i.body,i.state FROM drive_version v
                          JOIN drive_index i ON v.id=i.file_id WHERE v.id=?""", (identifier,)).fetchone()
        require(item)
        check(db, store.user, item["origin"])
        return dict(item)


def to_knowledge(store, identifier, title):
    """Explicit publication of an independent project draft, never automatic."""
    title = title.strip()
    require(0 < len(title) <= 160 and "\x00" not in title)
    with store.connection(write=True) as db:
        item = db.execute("""SELECT v.*,i.body,i.state FROM drive_version v
                          JOIN drive_index i ON v.id=i.file_id WHERE v.id=?""", (identifier,)).fetchone()
        require(item)
        check(db, store.user, item["origin"], write=True)
        require(item["origin"].split(":")[0] in ("personal", "project", "task", "document"))
        require(item["path"].lower().endswith((".txt", ".md", ".markdown")) and item["body"].strip())
        require(len(item["body"]) <= 8000, "Check field lengths")
        require(not db.execute("SELECT 1 FROM document WHERE title=? AND kind='knowledge'", (title,)).fetchone(),
                "Specify the current document version")
        key = db.execute("""INSERT INTO document(kind,title,version,body,author)
                         VALUES('knowledge',?,1,?,?) RETURNING id""", (title, item["body"], store.user)).fetchone()[0]
        db.execute("INSERT INTO drive_document VALUES(?,?)", (key, identifier))
        event(db, store.user, "knowledge", title)
        return key
