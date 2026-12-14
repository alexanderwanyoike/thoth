"""An answer's task list: the steps the model plans, in Osiris's words."""

from __future__ import annotations

from dataclasses import dataclass

from thoth.engine.domain.progress import Progress


@dataclass(frozen=True)
class Task:
    text: str
    progress: Progress
