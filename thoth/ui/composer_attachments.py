"""What the composer holds for the next question. It draws nothing."""

from collections.abc import Callable
from pathlib import Path

from thoth.engine import Attachment

type Keep = Callable[[Path, str], Attachment]
type Background = Callable[
    [Callable[[], Attachment | str], Callable[[Attachment | str], None]], None
]


class ComposerAttachments:
    """The pictures and videos added to the composer, kept by the service as
    they are added, and a word for the last one that could not be."""

    def __init__(
        self, keep: Keep, background: Background, changed: Callable[[], None]
    ) -> None:
        self._keep = keep
        self._background = background
        self._changed = changed
        self._attached: list[Attachment] = []
        self.problem: str | None = None

    @property
    def attached(self) -> tuple[Attachment, ...]:
        return tuple(self._attached)

    def add(self, source: Path, name: str) -> None:
        self.problem = None

        def keep() -> Attachment | str:
            try:
                return self._keep(source, name)
            except (ValueError, OSError) as error:
                return f"{name}: {error}"

        self._background(keep, self._added)

    def add_pasted(self, written: Path, name: str) -> None:
        """Add a picture the window wrote to hand over, and remove that file
        once the service has kept its copy or refused it."""
        self.problem = None

        def keep() -> Attachment | str:
            try:
                return self._keep(written, name)
            except (ValueError, OSError) as error:
                return f"{name}: {error}"
            finally:
                written.unlink(missing_ok=True)

        self._background(keep, self._added)

    def _added(self, kept: Attachment | str) -> None:
        if isinstance(kept, str):
            self.problem = kept
        else:
            self._attached.append(kept)
        self._changed()

    def remove(self, attachment: Attachment) -> None:
        self._attached.remove(attachment)
        self._changed()

    def take(self) -> tuple[Attachment, ...]:
        taken = self.attached
        self._attached.clear()
        return taken
