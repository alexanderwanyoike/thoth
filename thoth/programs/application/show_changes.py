from collections.abc import Sequence

from osiris.platform import CommandError

from thoth.changes import file_changes
from thoth.engine import FileChange
from thoth.programs.domain.changes_read import ChangesRead
from thoth.programs.ports import ProgramHistory


class ShowChanges:
    """What a question changed, from the Programs' history."""

    def __init__(self, history: ProgramHistory) -> None:
        self._history = history

    def read(self, commits: Sequence[tuple[str, str]]) -> ChangesRead:
        files: list[FileChange] = []
        gone: list[str] = []
        replaced = False
        for name, commit in commits:
            try:
                if self._history.held(name, [commit]):
                    files += file_changes(name, self._history.patch(name, commit))
                else:
                    replaced = True
            except CommandError:
                gone.append(name)
        return ChangesRead(tuple(files), tuple(gone), replaced)
