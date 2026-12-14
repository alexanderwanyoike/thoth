from typing import Literal

from thoth.engine import Progress, Task
from thoth.way_in.typed_form import TypedForm


class TaskForm(TypedForm[Literal["task"]]):
    text: str
    progress: str


def encode_task(task: Task) -> TaskForm:
    return {"type": "task", "text": task.text, "progress": task.progress.value}


def decode_task(form: TaskForm) -> Task:
    return Task(form["text"], Progress(form["progress"]))
