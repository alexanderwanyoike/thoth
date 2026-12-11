"""opencode's tool inputs, read into Osiris's action fields."""

from __future__ import annotations

from collections.abc import Mapping

from thoth.engine import ActionFields, Progress, Task

#: Each field's keys, in the order looked for: opencode's tools name the same
#: thing differently, and a write gives its new text as its content.
_KEYS: dict[str, tuple[str, ...]] = {
    "command": ("command",),
    "path": ("path", "filePath", "file_path"),
    "pattern": ("pattern",),
    "url": ("url",),
    "query": ("query",),
    "agent": ("agent",),
    "old_text": ("oldString", "old_string"),
    "new_text": ("newString", "new_string", "content"),
    "patch": ("patchText",),
}

#: opencode's task statuses, in its own words.
_PROGRESS = {
    "pending": Progress.TO_DO,
    "in_progress": Progress.UNDER_WAY,
    "completed": Progress.DONE,
    "cancelled": Progress.DROPPED,
}


def _text(given: Mapping[str, object], keys: tuple[str, ...]) -> str:
    for key in keys:
        if isinstance(value := given.get(key), str):
            return value
    return ""


def _tasks(given: Mapping[str, object]) -> tuple[Task, ...]:
    """The whole list a todowrite call carries; a status it does not say is to do."""
    items = given.get("todos")
    if not isinstance(items, list):
        return ()
    return tuple(
        Task(
            str(item.get("content", "")),
            _PROGRESS.get(str(item.get("status")), Progress.TO_DO),
        )
        for item in items
        if isinstance(item, dict)
    )


def fields_of(given: Mapping[str, object]) -> ActionFields:
    return ActionFields(
        **{field: _text(given, keys) for field, keys in _KEYS.items()},
        tasks=_tasks(given),
    )
