"""An answer's task list: the steps the model plans, in Osiris's words."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Progress(Enum):
    TO_DO = "to do"
    UNDER_WAY = "under way"
    DONE = "done"
    DROPPED = "dropped"


@dataclass(frozen=True)
class Task:
    text: str
    progress: Progress
