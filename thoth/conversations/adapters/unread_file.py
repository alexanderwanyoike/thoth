from pathlib import Path

from osiris.platform import FileSystem

#: Relative to the home: state the Harness keeps, not the person's data.
UNREAD_FILE = ".local/state/osiris/harness/unread"


class UnreadFile:
    """The unread Conversations, one session per line."""

    def __init__(self, files: FileSystem, home: Path) -> None:
        self._files = files
        self._path = home / UNREAD_FILE

    def sessions(self) -> frozenset[str]:
        if not self._files.exists(self._path):
            return frozenset()
        return frozenset(self._files.read(self._path).split())

    def keep(self, sessions: frozenset[str]) -> None:
        self._files.write(self._path, "".join(f"{s}\n" for s in sorted(sessions)))
