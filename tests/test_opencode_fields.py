"""The opencode adapter fills each tool call's Osiris fields, so nothing above
it reads opencode's own input keys."""

from __future__ import annotations

from typing import Any

import pytest

from thoth.engine import ActionFields, Progress, Task, ToolCalled
from thoth.engine.adapters.opencode.events import EventReader

SESSION = "ses_1"


def called(tool: str, given: dict[str, Any]) -> ToolCalled:
    reader = EventReader()
    reader.read(
        {
            "type": "session.tool.input.started",
            "data": {"sessionID": SESSION, "id": "c1", "name": tool},
        }
    )
    event = reader.read(
        {
            "type": "session.tool.called",
            "data": {
                "sessionID": SESSION,
                "id": "c1",
                "input": given,
                "executed": False,
            },
        }
    )
    assert isinstance(event, ToolCalled)
    return event


@pytest.mark.parametrize(
    ("tool", "given", "fields"),
    [
        ("bash", {"command": "ls /etc"}, ActionFields(command="ls /etc")),
        (
            "edit",
            {"filePath": "/a", "oldString": "x", "newString": "y"},
            ActionFields(path="/a", old_text="x", new_text="y"),
        ),
        (
            "edit",
            {"file_path": "/a", "old_string": "x", "new_string": "y"},
            ActionFields(path="/a", old_text="x", new_text="y"),
        ),
        (
            "write",
            {"filePath": "/a", "content": "z"},
            ActionFields(path="/a", new_text="z"),
        ),
        ("apply_patch", {"patchText": "*** Begin"}, ActionFields(patch="*** Begin")),
        ("grep", {"pattern": "p", "path": "/d"}, ActionFields(pattern="p", path="/d")),
        ("webfetch", {"url": "https://x.test"}, ActionFields(url="https://x.test")),
        ("websearch", {"query": "q"}, ActionFields(query="q")),
        ("subagent", {"agent": "reviewer"}, ActionFields(agent="reviewer")),
        ("osiris_apply_theme", {"theme": "nord"}, ActionFields()),
    ],
)
def test_a_tool_call_carries_its_osiris_fields(
    tool: str, given: dict[str, Any], fields: ActionFields
) -> None:
    assert called(tool, given).fields == fields


def test_a_task_list_carries_its_tasks_in_osiris_words() -> None:
    given = {
        "todos": [
            {"content": "a", "status": "pending"},
            {"content": "b", "status": "in_progress"},
            {"content": "c", "status": "completed"},
            {"content": "d", "status": "cancelled"},
            {"content": "e"},
            {"content": "f", "status": "blocked"},
            "not a task",
        ]
    }
    assert called("todowrite", given).fields.tasks == (
        Task("a", Progress.TO_DO),
        Task("b", Progress.UNDER_WAY),
        Task("c", Progress.DONE),
        Task("d", Progress.DROPPED),
        Task("e", Progress.TO_DO),
        Task("f", Progress.TO_DO),
    )


def test_a_task_list_it_cannot_read_has_no_tasks() -> None:
    assert called("todowrite", {"todos": "make two files"}).fields.tasks == ()
