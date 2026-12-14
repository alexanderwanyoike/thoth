from collections.abc import Mapping
from typing import Literal

from thoth.engine import ActionFields
from thoth.way_in.task import TaskForm, decode_task, encode_task
from thoth.way_in.typed_form import TypedForm

type FieldText = str | dict[Literal["input"], str]


class ActionFieldsForm(TypedForm[Literal["action_fields"]]):
    command: FieldText
    path: FieldText
    pattern: FieldText
    url: FieldText
    query: FieldText
    agent: FieldText
    old_text: FieldText
    new_text: FieldText
    patch: FieldText
    tasks: list[TaskForm]


def encode_action_fields(
    fields: ActionFields, given: Mapping[str, object]
) -> ActionFieldsForm:
    def text(value: str) -> FieldText:
        if not value:
            return value
        for key, item in given.items():
            if item == value and len(value) > len(key) + len('{"input":}'):
                return {"input": key}
        return value

    return {
        "type": "action_fields",
        "command": text(fields.command),
        "path": text(fields.path),
        "pattern": text(fields.pattern),
        "url": text(fields.url),
        "query": text(fields.query),
        "agent": text(fields.agent),
        "old_text": text(fields.old_text),
        "new_text": text(fields.new_text),
        "patch": text(fields.patch),
        "tasks": [encode_task(task) for task in fields.tasks],
    }


def decode_action_fields(
    form: ActionFieldsForm, given: Mapping[str, object]
) -> ActionFields:
    def text(field: FieldText) -> str:
        if isinstance(field, str):
            return field
        value = given.get(field["input"])
        if not isinstance(value, str):
            raise ValueError("Action field refers to a missing or non-text input")
        return value

    return ActionFields(
        command=text(form["command"]),
        path=text(form["path"]),
        pattern=text(form["pattern"]),
        url=text(form["url"]),
        query=text(form["query"]),
        agent=text(form["agent"]),
        old_text=text(form["old_text"]),
        new_text=text(form["new_text"]),
        patch=text(form["patch"]),
        tasks=tuple(decode_task(task) for task in form["tasks"]),
    )
