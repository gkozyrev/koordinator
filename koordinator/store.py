import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from koordinator.postgres import Scope


QUESTION_SCHEMA = """
    CREATE TABLE IF NOT EXISTS question (
        id INTEGER PRIMARY KEY,
        source TEXT REFERENCES task(id),
        target TEXT REFERENCES task(id),
        first_task TEXT NOT NULL,
        second_task TEXT NOT NULL,
        area TEXT NOT NULL,
        sender TEXT NOT NULL,
        recipient TEXT NOT NULL,
        message TEXT NOT NULL,
        reply TEXT,
        decision TEXT,
        decided_by TEXT,
        updated_at TEXT NOT NULL
    )
"""
MATERIAL_DEFAULTS = {"title": "", "description": "", "plan": "", "checklist": []}
MAX_ATTACHMENT_BYTES = 2 * 1024 * 1024
MAX_ATTACHMENTS = 20


def timestamp():
    return datetime.now(UTC).isoformat(timespec="seconds")


class CoordinationError(Exception):
    pass


class Store:
    def __init__(self, path: Path | Scope):
        self.path = path
        if isinstance(path, Scope):
            return
        with self.connection() as db:
            db.executescript("""
                PRAGMA journal_mode = WAL;
                CREATE TABLE IF NOT EXISTS task (
                    id TEXT PRIMARY KEY,
                    owner TEXT NOT NULL,
                    details TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    revision INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS task_attachment (
                    task_id TEXT NOT NULL REFERENCES task(id),
                    id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    media_type TEXT NOT NULL,
                    size INTEGER NOT NULL,
                    content BLOB NOT NULL,
                    PRIMARY KEY (task_id, id)
                );
            """)

        with self.connection(write=True) as db:
            columns = {column["name"]: column for column in db.execute("PRAGMA table_info(question)")}
            if columns and columns["source"]["notnull"]:
                db.execute("ALTER TABLE question RENAME TO question_legacy")
                db.execute(QUESTION_SCHEMA)
                author = "decided_by" if "decided_by" in columns else "CASE WHEN decision IS NOT NULL THEN sender END"
                db.execute(f"""
                    INSERT INTO question
                    SELECT id, source, target, first_task, second_task, area,
                           sender, recipient, message, reply, decision, {author}, updated_at
                    FROM question_legacy
                """)
            else:
                db.execute(QUESTION_SCHEMA)
            db.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS pending_question_by_scope
                ON question (first_task, second_task, area) WHERE decision IS NULL
            """)

    @contextmanager
    def connection(self, *, write=False):
        if isinstance(self.path, Scope):
            with self.path.connection(write=write) as db:
                yield db
            return
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def rename_user(self, previous, current):
        with self.connection(write=True) as db:
            db.execute("UPDATE task SET owner = ? WHERE owner = ?", (current, previous))
            db.execute("UPDATE question SET sender = ? WHERE sender = ?", (current, previous))
            db.execute("UPDATE question SET recipient = ? WHERE recipient = ?", (current, previous))
            db.execute("UPDATE question SET decided_by = ? WHERE decided_by = ?", (current, previous))

    @staticmethod
    def task(db, task_id):
        row = db.execute("SELECT * FROM task WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            raise CoordinationError(f"Unknown task: {task_id}")
        task = dict(row)
        task.update(MATERIAL_DEFAULTS | json.loads(task.pop("details")))
        return task

    @staticmethod
    def overlaps(db, task):
        matches = []
        if task["status"] == "done":
            return matches
        rows = db.execute("SELECT * FROM task WHERE status != 'done' AND id != ? ORDER BY id", (task["id"],))
        for row in rows:
            areas = set(json.loads(row["details"])["areas"]) & set(task["areas"])
            if areas:
                matches.append({"task_id": row["id"], "owner": row["owner"], "areas": sorted(areas)})
        return matches

    def snapshot(self, actor, task_id=None, *, completed=False):
        with self.connection() as db:
            if task_id is None:
                rows = db.execute(
                    "SELECT id FROM task WHERE (status = 'done') = ? ORDER BY updated_at DESC, id", (completed,),
                )
                tasks = [self.task(db, row["id"]) for row in rows]
                for task in tasks:
                    for key in ("description", "plan", "checklist"):
                        task.pop(key)
                questions = db.execute("SELECT * FROM question WHERE decision IS NULL ORDER BY id")
            else:
                task = self.task(db, task_id)
                task["attachments"] = self.attachments(db, task_id)
                tasks = [task]
                questions = db.execute("SELECT * FROM question WHERE source = ? OR target = ? ORDER BY id",
                                       (task_id, task_id))
            return {
                "you": actor,
                "tasks": [{**task, "overlaps": self.overlaps(db, task)} for task in tasks],
                "questions": [self.public_question(row) for row in questions],
            }

    def claim(self, actor, task_id, details, *, assignee=None):
        owner = assignee or actor
        with self.connection(write=True) as db:
            cursor = db.execute(
                "INSERT INTO task (id, owner, details, updated_at) VALUES (?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
                (task_id, owner, json.dumps(details), timestamp()),
            )
            task = self.task(db, task_id)
            return {
                "claimed": task["owner"] == owner and task["status"] != "done",
                "created": cursor.rowcount == 1,
                "task": task,
                "overlaps": self.overlaps(db, task),
            }

    def update(self, actor, task_id, revision, changes, status):
        with self.connection(write=True) as db:
            task = self.task(db, task_id)
            if task["owner"] != actor:
                raise CoordinationError(f"Task belongs to {task['owner']}")
            if task["revision"] != revision:
                raise CoordinationError("Task changed. Read coordination_status and reapply your update.")
            details = {key: task[key] for key in ("summary", "areas", "merge_requests", "blocker", *MATERIAL_DEFAULTS)}
            next_status = status or task["status"]
            if next_status == task["status"] and all(details[key] == value for key, value in changes.items()):
                return {"task": task, "overlaps": self.overlaps(db, task)}
            details.update(changes)
            db.execute(
                "UPDATE task SET details = ?, status = ?, revision = revision + 1, updated_at = ? WHERE id = ?",
                (json.dumps(details), next_status, timestamp(), task_id),
            )
            task = self.task(db, task_id)
            return {"task": task, "overlaps": self.overlaps(db, task)}

    def set_checklist_item(self, actor, task_id, revision, index, done):
        with self.connection(write=True) as db:
            task = self.task(db, task_id)
            if task["owner"] != actor:
                raise CoordinationError(f"Task belongs to {task['owner']}")
            if task["revision"] != revision:
                raise CoordinationError("Task changed. Read coordination_status and reapply your update.")
            checklist = task["checklist"]
            if not 0 <= index < len(checklist):
                raise CoordinationError("Unknown checklist item.")
            if checklist[index]["done"] != done:
                checklist[index]["done"] = done
                details = json.loads(db.execute("SELECT details FROM task WHERE id=?", (task_id,)).fetchone()[0])
                details["checklist"] = checklist
                db.execute(
                    "UPDATE task SET details = ?, "
                    "revision = revision + 1, updated_at = ? WHERE id = ?",
                    (json.dumps(details), timestamp(), task_id),
                )
            return {"task": self.task(db, task_id)}

    def add_attachment(self, actor, task_id, name, media_type, content):
        size = len(content)
        if not 0 < size <= MAX_ATTACHMENT_BYTES:
            raise CoordinationError("Attachment must be between 1 byte and 2 MiB.")
        metadata = json.dumps([name, media_type]).encode()
        attachment_id = sha256(metadata + b"\0" + content).hexdigest()
        with self.connection(write=True) as db:
            task = self.task(db, task_id)
            if task["owner"] != actor:
                raise CoordinationError(f"Task belongs to {task['owner']}")
            exists = db.execute("SELECT 1 FROM task_attachment WHERE task_id = ? AND id = ?",
                                (task_id, attachment_id)).fetchone()
            if not exists:
                count = db.execute("SELECT count(*) FROM task_attachment WHERE task_id = ?", (task_id,)).fetchone()[0]
                if count >= MAX_ATTACHMENTS:
                    raise CoordinationError("A task can have at most 20 attachments.")
                values = (task_id, attachment_id, name, media_type, size)
                if hasattr(db, "scope"):
                    from koordinator.drive import attachment_file
                    ref = attachment_file(db, actor, task_id, name, content)
                    db.execute("INSERT INTO task_attachment(task_id,id,name,media_type,size,drive_id) VALUES (?,?,?,?,?,?)",
                               (*values, ref))
                else:
                    db.execute("INSERT INTO task_attachment(task_id,id,name,media_type,size,content) VALUES (?,?,?,?,?,?)",
                               (*values, content))
                db.execute("UPDATE task SET revision = revision + 1, updated_at = ? WHERE id = ?",
                           (timestamp(), task_id))
        return {"id": attachment_id, "name": name, "media_type": media_type, "size": size}

    @staticmethod
    def attachments(db, task_id):
        rows = db.execute(
            "SELECT id, name, media_type, size FROM task_attachment WHERE task_id = ? ORDER BY " +
            ("rowid" if isinstance(db, sqlite3.Connection) else "position"),
            (task_id,),
        )
        return [dict(row) for row in rows]

    def linked_materials(self, question):
        with self.connection() as db:
            materials = []
            for task_id in dict.fromkeys((question["source"], question["target"])):
                if not task_id:
                    continue
                task = self.task(db, task_id)
                task["attachments"] = self.attachments(db, task_id)
                if task["attachments"] or task["plan"]:
                    materials.append(task)
            return materials

    def attachment(self, task_id, attachment_id):
        with self.connection() as db:
            row = db.execute("SELECT id, name, media_type, size, content FROM task_attachment WHERE task_id = ? AND id = ?",
                             (task_id, attachment_id)).fetchone()
            if row is None:
                raise CoordinationError("Unknown attachment.")
            result = dict(row)
            if result["content"] is None:
                from koordinator.storage import Storage
                backend, key = db.execute("""SELECT backend,object_key FROM drive_version v JOIN task_attachment a
                    ON a.drive_id=v.id WHERE a.task_id=? AND a.id=?""", (task_id, attachment_id)).fetchone()
                with Storage(db.scope, backend).read(key) as stream:
                    result["content"] = stream.read(MAX_ATTACHMENT_BYTES + 1)
            return result

    @staticmethod
    def public_question(row):
        return {key: row[key] for key in row.keys() if key not in {"first_task", "second_task"}}

    def ask(self, actor, source, target, area, message, *, recipient=None):
        if recipient is None and (source is None or target is None):
            raise CoordinationError("Provide a recipient login or both task IDs.")
        with self.connection(write=True) as db:
            sender_task = self.task(db, source) if source is not None else None
            target_task = self.task(db, target) if target is not None else None
            recipient_user = recipient or target_task["owner"]
            if recipient_user == actor or (sender_task and sender_task["owner"] != actor):
                raise CoordinationError("Ask from your task to a colleague's task.")
            if target_task and target_task["owner"] != recipient_user:
                raise CoordinationError("The linked task does not belong to the recipient.")
            if any(task["status"] == "done" for task in (sender_task, target_task) if task):
                raise CoordinationError("Linked tasks must be active or blocked.")
            if recipient is None:
                pair = sorted((source, target))
            else:
                pair = (f"@{actor}:{source or ''}", f"@{recipient}:{target or ''}")
            cursor = db.execute(
                """INSERT INTO question
                   (source, target, first_task, second_task, area, sender, recipient, message, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING""",
                (source, target, *pair, area, actor, recipient_user, message, timestamp()),
            )
            row = db.execute(
                "SELECT * FROM question WHERE first_task = ? AND second_task = ? AND area = ? AND decision IS NULL",
                (*pair, area),
            ).fetchone()
            return {"created": cursor.rowcount == 1, "question": self.public_question(row)}

    def decisions(self):
        with self.connection() as db:
            return [self.public_question(row) for row in db.execute(
                "SELECT * FROM question WHERE decision IS NOT NULL ORDER BY updated_at DESC, id DESC"
            )]

    def question(self, question_id):
        with self.connection() as db:
            row = db.execute("SELECT * FROM question WHERE id = ?", (question_id,)).fetchone()
            if row is None:
                raise CoordinationError("Unknown question.")
            return self.public_question(row)

    def respond(self, actor, question_id, action, text, *, may_close=False):
        with self.connection(write=True) as db:
            query = "SELECT * FROM question WHERE id = ?"
            row = db.execute(query, (question_id,)).fetchone()
            if row is None:
                raise CoordinationError("Unknown question.")
            if row["decision"] is not None:
                raise CoordinationError("Question already closed.")
            if action == "reply":
                if row["recipient"] != actor:
                    raise CoordinationError("Only the recipient can reply.")
                if row["reply"] is not None:
                    raise CoordinationError("Question already has a reply.")
                db.execute("UPDATE question SET reply = ?, updated_at = ? WHERE id = ?",
                           (text, timestamp(), question_id))
            else:
                if row["sender"] != actor and not may_close:
                    raise CoordinationError("Only the sender can close this question.")
                db.execute("UPDATE question SET decision = ?, decided_by = ?, updated_at = ? WHERE id = ?",
                           (text, actor, timestamp(), question_id))
            return self.public_question(db.execute(query, (question_id,)).fetchone())
