from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from thoth.history import project_program
from thoth.picker import Entry, Reference, project_files
from thoth.programs import NoSuchProgram


@dataclass(frozen=True)
class OfferedPicks:
    """What @ offers in a folder: a Program's files in its own folder, and the
    connectors' resources there. A Screen names picks by path or URI and the
    Engine reads them to the model, so a question may name nothing else."""

    _home: Path
    #: A Program's files, relative to its folder.
    _files: Callable[[str], list[Path]]
    #: The servers and resources the connectors offer in a folder.
    _resources: Callable[[Path], list[Entry]]
    #: Where a path really is, through any link.
    _real: Callable[[Path], Path]

    def unpicked(
        self, references: tuple[Reference, ...], folder: Path | None
    ) -> Reference | None:
        """The first reference @ does not offer in ``folder``, if any."""
        where = folder or self._home
        read = [r for r in references if r.entry.kind in ("file", "resource")]
        offered = {(e.kind, e.key) for e in self._offered(where, read)}
        return next(
            (r for r in read if (r.entry.kind, r.entry.key) not in offered), None
        )

    def _offered(self, folder: Path, read: list[Reference]) -> list[Entry]:
        kinds = {r.entry.kind for r in read}
        offered = self._resources(folder) if "resource" in kinds else []
        program = project_program(folder, self._home)
        if "file" in kinds and program is not None:
            # A folder in ~/Code the person made themselves, or one that cannot
            # be read, offers no files.
            with suppress(NoSuchProgram, OSError):
                offered += project_files(folder, self._inside(folder, program))
        return offered

    def _inside(self, folder: Path, program: str) -> list[Path]:
        """The Program's files that are in its folder, through any link, as
        the Engine follows links when it reads."""
        real = self._real(folder)
        return [
            file
            for file in self._files(program)
            if self._real(folder / file).is_relative_to(real)
        ]
