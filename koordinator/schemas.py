from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from koordinator.projects import SLUG
from koordinator.store import MAX_ATTACHMENT_BYTES


def validate_mr(value: str) -> str:
    url = urlsplit(value)
    path, marker, number = url.path.partition("/-/merge_requests/")
    if (url.scheme != "https" or url.netloc != "gitlab.com" or
            len(path.split("/")) < 3 or not marker or not number.isascii() or
            not number.isdecimal() or url.query or url.fragment):
        raise ValueError("Use a GitLab.com merge request link without query or fragment.")
    return value


TaskId = Annotated[str, StringConstraints(
    strip_whitespace=True, to_lower=True, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$",
)]
Area = Annotated[str, StringConstraints(
    strip_whitespace=True, to_lower=True, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9:._/-]{0,95}$",
)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]
MR = Annotated[str, StringConstraints(max_length=400), AfterValidator(validate_mr)]
Areas = Annotated[list[Area], Field(max_length=16)]
Links = Annotated[list[MR], Field(max_length=12)]
ProjectId = Annotated[str, StringConstraints(pattern=SLUG)]
TaskStatus = Literal["active", "blocked", "done"]
Login = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[a-z0-9][a-z0-9._-]{0,63}$")]
Title = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]
Markdown = Annotated[str, StringConstraints(max_length=32000)]
Filename = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=180,
                                             pattern=r"^[^/\\\x00-\x1F\x7F]+$")]
MediaType = Annotated[str, StringConstraints(
    max_length=120, pattern=r"^[A-Za-z0-9!#$&^_.+\-]+/[A-Za-z0-9!#$&^_.+\-]+$",
)]
AttachmentId = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
AttachmentBase64 = Annotated[str, StringConstraints(max_length=4 * ((MAX_ATTACHMENT_BYTES + 2) // 3))]


def one_line(value: str) -> str:
    if len(value.splitlines()) != 1:
        raise ValueError("A checklist item must fit on one line.")
    return value


class ChecklistItem(BaseModel):
    text: Annotated[Note, AfterValidator(one_line)]
    done: bool = False


Checklist = Annotated[list[ChecklistItem], Field(max_length=50)]


class TaskMaterials(BaseModel):
    title: Title = ""
    description: Markdown = ""
    plan: Markdown = ""
    checklist: Checklist = Field(default_factory=list)
