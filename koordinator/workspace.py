"""Project-local permissions, events, process versions and quality records."""
import json
from contextlib import contextmanager
from time import time

from koordinator.store import CoordinationError, Store, timestamp


ROLES = {
    "viewer": {"read"},
    "worker": {"read", "write", "files"},
    "lead": {"read", "write", "files", "assign", "manage"},
    "legacy": {"read", "write", "files", "assign"},
    "agent": {"read", "write"},
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS access (
    login TEXT PRIMARY KEY, role TEXT NOT NULL, sponsor TEXT, expires INTEGER,
    enabled INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS event (
    seq INTEGER PRIMARY KEY, at TEXT NOT NULL, actor TEXT NOT NULL,
    sponsor TEXT, action TEXT NOT NULL, subject TEXT NOT NULL, note TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS document (
    id INTEGER PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, version INTEGER NOT NULL,
    body TEXT NOT NULL, author TEXT NOT NULL, approved_by TEXT,
    UNIQUE(kind, title, version)
);
CREATE TABLE IF NOT EXISTS origin_finding (
    document INTEGER PRIMARY KEY REFERENCES document(id),
    finding INTEGER NOT NULL REFERENCES finding(id)
);
CREATE TABLE IF NOT EXISTS run (
    task_id TEXT PRIMARY KEY REFERENCES task(id), process INTEGER NOT NULL REFERENCES document(id),
    step INTEGER NOT NULL DEFAULT 0, waiting INTEGER NOT NULL DEFAULT 0, evidence TEXT,
    revision INTEGER NOT NULL DEFAULT 1, submitted_revision INTEGER
);
CREATE TABLE IF NOT EXISTS finding (
    id INTEGER PRIMARY KEY, task_id TEXT NOT NULL REFERENCES task(id), author TEXT NOT NULL,
    issue TEXT NOT NULL, correction TEXT, verified_by TEXT, previous INTEGER REFERENCES finding(id)
);
"""


def require(ok, message="Недостаточно прав"):
    if not ok:
        raise CoordinationError(message)


def event(db, actor, action, subject, note=""):
    db.execute("""INSERT INTO event(at,actor,sponsor,action,subject,note)
                  VALUES(?,?,(SELECT sponsor FROM access WHERE login=?),?,?,?)""",
               (timestamp(), actor, actor, action, str(subject), note))


def rights(db, user):
    row = db.execute("SELECT * FROM access WHERE login=? AND enabled=1", (user,)).fetchone()
    if not row or (row["expires"] is not None and row["expires"] <= time()):
        return set()
    allowed = ROLES[row["role"]]
    if row["role"] == "agent":
        sponsor = db.execute("SELECT role FROM access WHERE login=?", (row["sponsor"],)).fetchone()
        if not sponsor or sponsor[0] == "agent":
            return set()
        return allowed & rights(db, row["sponsor"])
    return allowed


class Workspace(Store):
    def __init__(self, path):
        super().__init__(path)
        with self.connection() as db:
            db.executescript(SCHEMA)

    def grant(self, actor, login, role, sponsor=None, expires=None, enabled=True):
        require(role in ROLES and actor != login)
        with self.connection(write=True) as db:
            if role == "agent" and enabled:
                require(expires and expires > time() and sponsor != login and "write" in rights(db, sponsor))
                require(db.execute("SELECT role FROM access WHERE login=?", (sponsor,)).fetchone()[0] != "agent")
            elif role != "agent":
                require(not sponsor)
            db.execute("INSERT OR REPLACE INTO access VALUES(?,?,?,?,?)",
                       (login, role, sponsor, expires, int(enabled)))
            event(db, actor, "grant" if enabled else "revoke", login, json.dumps([role, sponsor, expires]))

    def members(self):
        with self.connection() as db:
            return [r[0] for r in db.execute("SELECT login FROM access ORDER BY login") if rights(db, r[0])]

    def bind(self, user):
        return SessionStore(self.path, user)


class SessionStore(Store):
    """Reuse Store operations while authorizing and auditing in their own transaction."""
    def __init__(self, path, user):
        self.path = path
        self.user = user

    @contextmanager
    def connection(self, *, write=False):
        with super().connection(write=write) as db:
            require(("write" if write else "read") in rights(db, self.user))
            yield db

    def change(self, action, subject, operation, *args, permission="write", **kwargs):
        # Store opens a transaction for each operation. Bind a short-lived adapter
        # to this transaction so permissions, mutation and event commit together.
        with self.connection(write=True) as db:
            require(permission in rights(db, self.user))
            if action == "assign":
                require("write" in rights(db, kwargs["assignee"]))
            if action == "ask" and kwargs.get("recipient"):
                require("write" in rights(db, kwargs["recipient"]))
            closing = action == "update" and args[-1] == "done"
            if closing:
                run = db.execute("SELECT * FROM run WHERE task_id=?", (subject,)).fetchone()
                if run:
                    require(run["step"] == len(steps(db, run)), "Сначала согласуйте все этапы")
                    task = self.task(db, subject)
                    require(all(task.get(k) == v for k, v in args[-2].items()),
                            "Сохраните изменения отдельно и повторно согласуйте результат")
            before = db.total_changes
            result = operation(Transaction(db), self.user, *args, **kwargs)
            if db.total_changes != before:
                if action == "ask":
                    subject = result["question"]["id"]
                note = ""
                if action in ("assign", "claim", "update", "checklist", "attach"):
                    task = self.task(db, subject)
                    note = f'{task["owner"]} · {task["status"]} · v{task["revision"]}'
                    if not closing:
                        self.reopen_review(db, subject)
                event(db, self.user, action, subject, note)
            return result

    def reopen_review(self, db, task_id):
        run = db.execute("SELECT * FROM run WHERE task_id=?", (task_id,)).fetchone()
        if run and run["step"] == len(steps(db, run)):
            db.execute("""UPDATE run SET step=step-1, revision=revision+1, evidence=NULL,
                          submitted_revision=NULL WHERE task_id=?""", (task_id,))
            event(db, self.user, "review_reopened", task_id)

    def claim(self, actor, task_id, details, *, assignee=None):
        return self.change("assign" if assignee else "claim", task_id, Store.claim, task_id, details,
                           assignee=assignee, permission="assign" if assignee else "write")

    def update(self, actor, task_id, revision, changes, status):
        return self.change("update", task_id, Store.update, task_id, revision, changes, status)

    def set_checklist_item(self, actor, task_id, revision, index, done):
        return self.change("checklist", task_id, Store.set_checklist_item, task_id, revision, index, done)

    def add_attachment(self, actor, task_id, name, media_type, content):
        return self.change("attach", task_id, Store.add_attachment, task_id, name, media_type, content,
                           permission="files")

    def attachment(self, task_id, attachment_id):
        with self.connection() as db:
            require("files" in rights(db, self.user))
            return Store.attachment(Transaction(db), task_id, attachment_id)

    def ask(self, actor, source, target, area, message, *, recipient=None):
        return self.change("ask", target, Store.ask, source, target, area, message, recipient=recipient)

    def respond(self, actor, question_id, action, text, *, may_close=False):
        return self.change(action, question_id, Store.respond, question_id, action, text, may_close=may_close)

    def memberships(self, db):
        return [dict(row) | {"active": bool(rights(db, row["login"]))}
                for row in db.execute("SELECT login,role,sponsor,expires,enabled FROM access")]

    def permissions(self):
        with self.connection() as db:
            return rights(db, self.user)

    def overview(self):
        with self.connection() as db:
            lead = "manage" in rights(db, self.user)

            def rows(sql):
                return [dict(row) for row in db.execute(sql)]
            return {
                "permissions": sorted(rights(db, self.user)),
                "documents": rows("SELECT d.*,f.finding FROM document d LEFT JOIN origin_finding f ON d.id=f.document ORDER BY d.id DESC"),
                "runs": rows("""SELECT run.*,title,version,body,owner FROM run
                    JOIN document ON document.id=process JOIN task ON task.id=task_id"""),
                "findings": rows("SELECT * FROM finding ORDER BY id DESC"),
                "events": rows("SELECT * FROM event ORDER BY seq DESC LIMIT 100" if lead else
                               "SELECT * FROM event WHERE action NOT IN ('grant','revoke') ORDER BY seq DESC LIMIT 100"),
                "summary": rows("SELECT owner,status,count(*) AS total FROM task GROUP BY owner,status"),
                "members": self.memberships(db) if lead else [],
            }

    def apply(self, action, subject, text="", version=0, ref=0):
        user = self.user
        subject, text = subject.strip(), text.strip()
        require(0 < len(subject) <= 160 and len(text) <= 8000, "Проверьте длину полей")
        with self.connection(write=True) as db:
            lead = "manage" in rights(db, user)
            if action in ("process", "rule", "knowledge"):
                require(text, "Добавьте содержание")
                if action == "process":
                    require(lead)
                    names = [s.strip() for s in text.splitlines() if s.strip()]
                    require(1 <= len(names) <= 20 and len(set(names)) == len(names), "Проверьте этапы")
                    text = "\n".join(names)
                latest = db.execute("SELECT coalesce(max(version),0) FROM document WHERE kind=? AND title=?",
                                    (action, subject)).fetchone()[0]
                require(latest == version, "Укажите текущую версию документа")
                record = db.execute("INSERT INTO document(kind,title,version,body,author) VALUES(?,?,?,?,?)",
                                    (action, subject, version + 1, text, user)).lastrowid
                if ref:
                    require(db.execute("SELECT id FROM finding WHERE id=?", (ref,)).fetchone(),
                            "Неизвестное замечание")
                    db.execute("INSERT INTO origin_finding VALUES(?,?)", (record, ref))
            elif action == "publish":
                require(lead)
                record = db.execute("""UPDATE document SET approved_by=? WHERE id=? AND approved_by IS NULL
                    AND NOT EXISTS (SELECT 1 FROM document newer WHERE newer.kind=document.kind
                    AND newer.title=document.title AND newer.version>document.version AND newer.approved_by IS NOT NULL)""",
                                    (user, subject)).rowcount
                require(record, "Версия недоступна")
            elif action in ("start", "submit", "approve", "return", "report", "transfer"):
                task = self.task(db, subject)
                owner = task["owner"] == user
                require(action == "report" or task["status"] != "done", "Задача завершена")
                if action == "start":
                    require(lead)
                    doc = db.execute("""SELECT id FROM document WHERE id=? AND kind='process'
                        AND approved_by IS NOT NULL AND version=(SELECT max(d.version) FROM document d
                        WHERE d.kind='process' AND d.title=document.title AND d.approved_by IS NOT NULL)""",
                                     (ref,)).fetchone()
                    require(doc, "Выберите действующую версию процесса")
                    record = db.execute("INSERT OR IGNORE INTO run(task_id,process) VALUES(?,?)",
                                        (subject, ref)).rowcount
                    require(record, "Процесс уже запущен")
                elif action == "transfer":
                    require(lead and "write" in rights(db, text) and version == task["revision"])
                    db.execute("UPDATE task SET owner=?, revision=revision+1, updated_at=? WHERE id=?",
                               (text, timestamp(), subject))
                    self.reopen_review(db, subject)
                    record = text
                elif action == "report":
                    require(text, "Опишите замечание")
                    if ref:
                        require(db.execute("SELECT id FROM finding WHERE id=?", (ref,)).fetchone())
                    record = db.execute("INSERT INTO finding(task_id,author,issue,previous) VALUES(?,?,?,?)",
                                        (subject, user, text, ref or None)).lastrowid
                else:
                    run = db.execute("SELECT * FROM run WHERE task_id=?", (subject,)).fetchone()
                    require(run and version == run["revision"] and run["step"] < len(steps(db, run)),
                            "Этап изменился или процесс завершён")
                    require(text, "Укажите результат или основание")
                    if action == "submit":
                        require(owner and not run["waiting"])
                    else:
                        require(lead and run["waiting"])
                        if action == "approve":
                            require(not owner and task["revision"] == run["submitted_revision"],
                                    "Нужен другой согласующий и актуальный результат")
                    db.execute("""UPDATE run SET revision=revision+1, step=step+?, waiting=?, evidence=?,
                                  submitted_revision=? WHERE task_id=?""",
                               (int(action == "approve"), int(action == "submit"), text, task["revision"], subject))
                    record = version + 1
            elif action in ("correct", "verify"):
                finding = db.execute("SELECT * FROM finding WHERE id=?", (subject,)).fetchone()
                require(finding and not finding["verified_by"] and text)
                if action == "correct":
                    require(self.task(db, finding["task_id"])["owner"] == user)
                    db.execute("UPDATE finding SET correction=? WHERE id=?", (text, subject))
                else:
                    correction = db.execute("""SELECT actor FROM event WHERE action='correct' AND subject=?
                                               ORDER BY seq DESC LIMIT 1""", (str(finding["id"]),)).fetchone()
                    require(lead and finding["correction"] and correction and correction[0] != user
                            and self.task(db, finding["task_id"])["owner"] != user)
                    db.execute("UPDATE finding SET verified_by=? WHERE id=?", (user, subject))
                record = subject
            else:
                raise CoordinationError("Неизвестное действие")
            event(db, user, action, str(int(subject)) if action in ("correct", "verify") else subject, text or str(ref or record))
            return {"action": action, "result": record}


class Transaction(Store):
    def __init__(self, db):
        self.db = db

    @contextmanager
    def connection(self, *, write=False):
        yield self.db


def steps(db, run):
    return db.execute("SELECT body FROM document WHERE id=?", (run["process"],)).fetchone()[0].splitlines()
