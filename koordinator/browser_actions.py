from typing import Annotated, Literal

from pydantic import BaseModel, Field

from koordinator.i18n import tr
from koordinator.projects import require_colleague
from koordinator.schemas import Area, Areas, Filename, Links, Login, MediaType, Note, TaskId, TaskMaterials, TaskStatus
from koordinator.store import CoordinationError


class TaskFields(TaskMaterials):
    task_id: TaskId
    summary: Note
    areas: Areas


class Claim(TaskFields):
    assignee: Login | None = None


class Update(TaskFields):
    revision: Annotated[int, Field(ge=1)]
    status: TaskStatus
    blocker: Note | None = None
    merge_requests: Links


class Ask(BaseModel):
    source: TaskId | None = None
    target: TaskId | None = None
    recipient: Login | None = None
    area: Area
    message: Note


class Respond(BaseModel):
    question_id: Annotated[int, Field(ge=1)]
    action: Literal["reply", "close"]
    text: Note


class ChecklistToggle(BaseModel):
    task_id: TaskId
    revision: Annotated[int, Field(ge=1)]
    index: Annotated[int, Field(ge=0)]
    done: bool


class Attachment(BaseModel):
    task_id: TaskId
    name: Filename
    media_type: MediaType


def submit(store, user, form, *, members=(), may_close=False):
    fields = dict(form)
    match fields.get("action"):
        case "claim" | "update":
            fields["areas"] = str(fields.get("areas", "")).replace(",", " ").split()
            if "checklist" in fields:
                checklist = []
                for line in fields["checklist"].splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    marker = line[:3].lower()
                    checklist.append({"text": line[3:] if marker in ("[ ]", "[x]") else line, "done": marker == "[x]"})
                fields["checklist"] = checklist
            if fields["action"] == "claim":
                fields["assignee"] = fields.get("assignee") or None
                task = Claim.model_validate(fields)
                if task.assignee is not None:
                    require_colleague(user, task.assignee, members)
                details = task.model_dump(exclude={"task_id", "assignee"})
                details.update(merge_requests=[], blocker=None)
                result = store.claim(user, task.task_id, details, assignee=task.assignee)
                if not result["claimed"]:
                    raise CoordinationError(tr('This task is already taken or complete.'))
                if task.assignee is not None:
                    return {"task": task.task_id}, tr('Task assigned.')
                return {"task": task.task_id}, tr('Task started.') if result["created"] else tr('You already own this task.')

            fields["merge_requests"] = str(fields.get("merge_requests", "")).split()
            fields["blocker"] = str(fields.get("blocker", "")).strip() or None
            task = Update.model_validate(fields)
            details = task.model_dump(exclude={"task_id", "revision", "status"}, exclude_unset=True)
            store.update(user, task.task_id, task.revision, details, task.status)
            return {"task": task.task_id}, tr('Changes saved.')
        case "ask":
            for key in ("source", "target", "recipient"):
                fields[key] = fields.get(key) or None
            question = Ask.model_validate(fields)
            if question.recipient is not None:
                require_colleague(user, question.recipient, members)
            result = store.ask(user, **question.model_dump())
            note = tr('Question sent.') if result["created"] else tr('This question is already open.')
            return {"question": result["question"]["id"]}, note
        case "reply" | "close":
            reply = Respond.model_validate(fields)
            question = store.respond(user, **reply.model_dump(), may_close=may_close)
            return {"question": question["id"]}, tr('Reply saved.') if reply.action == "reply" else tr('Decision saved.')
        case "checklist":
            item = ChecklistToggle.model_validate(fields)
            store.set_checklist_item(user, **item.model_dump())
            return {"task": item.task_id}, tr('Checklist updated.')
        case "attachment":
            content = fields.get("content")
            if not isinstance(content, bytes):
                raise CoordinationError(tr('Choose a file to upload.'))
            item = Attachment.model_validate(fields)
            store.add_attachment(user, **item.model_dump(), content=content)
            return {"task": item.task_id}, tr('File attached.')
        case _:
            raise CoordinationError(tr('Unknown action.'))
