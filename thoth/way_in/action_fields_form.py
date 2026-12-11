from typing import Literal

from thoth.engine import ActionFields
from thoth.way_in.task import TaskForm, decode_task, encode_task
from thoth.way_in.typed_form import TypedForm


class ActionFieldsForm(TypedForm[Literal["action_fields"]]):
    command: str
    path: str
    pattern: str
    url: str
    query: str
    agent: str
    old_text: str
    new_text: str
    patch: str
    tasks: list[TaskForm]


def encode_action_fields(fields: ActionFields) -> ActionFieldsForm:
    return {
        "type": "action_fields",
        "command": fields.command,
        "path": fields.path,
        "pattern": fields.pattern,
        "url": fields.url,
        "query": fields.query,
        "agent": fields.agent,
        "old_text": fields.old_text,
        "new_text": fields.new_text,
        "patch": fields.patch,
        "tasks": [encode_task(task) for task in fields.tasks],
    }


def decode_action_fields(form: ActionFieldsForm) -> ActionFields:
    return ActionFields(
        command=form["command"],
        path=form["path"],
        pattern=form["pattern"],
        url=form["url"],
        query=form["query"],
        agent=form["agent"],
        old_text=form["old_text"],
        new_text=form["new_text"],
        patch=form["patch"],
        tasks=tuple(decode_task(task) for task in form["tasks"]),
    )
