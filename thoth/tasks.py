"""The Engine's task list for an answer: the steps it plans, as it reports
them (#162). The Engine's adapter reads it into the tool call's fields."""

from __future__ import annotations

from thoth.engine import Action, Progress, Task

__all__ = ["TASK_TOOL", "Progress", "Task"]

#: The Engine's tool that reports the list.
TASK_TOOL = Action.TASKS
