from typing import Literal, TypedDict

from thoth.tasks import Progress, Task


class TaskForm(TypedDict):
    type: Literal["task"]
    text: str
    progress: str


def encode_task(task: Task) -> TaskForm:
    return {"type": "task", "text": task.text, "progress": task.progress.value}


def decode_task(form: TaskForm) -> Task:
    return Task(form["text"], Progress(form["progress"]))
