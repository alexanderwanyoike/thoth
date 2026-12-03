from dataclasses import dataclass

from thoth.engine import FileChange


@dataclass(frozen=True)
class ChangesRead:
    """What a question's commits changed: the files, the Programs that are
    gone, and whether a commit was rewritten later."""

    files: tuple[FileChange, ...]
    gone: tuple[str, ...]
    replaced: bool
