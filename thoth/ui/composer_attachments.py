"""What the composer holds for the next question. It draws nothing."""

from collections.abc import Callable
from pathlib import Path

from thoth.engine import Attachment

type Keep = Callable[[Path, str], Attachment]
type Background = Callable[
    [Callable[[], Attachment | str], Callable[[Attachment | str], None]], None
]


#: Why pictures wait while Osiris works.
BUSY = "Send pictures and videos once Osiris has answered"


class ComposerAttachments:
    """The pictures and videos added to the composer, kept by the service as
    they are added, and a word for the last one that could not be."""

    def __init__(
        self, keep: Keep, background: Background, changed: Callable[[], None]
    ) -> None:
        self._keep = keep
        self._background = background
        self._changed = changed
        #: Each file in the order it was added: its name, and its kept copy
        #: once the service has it. Keeps end in any order.
        self._slots: dict[int, tuple[str, Attachment | None]] = {}
        #: Where each held file came from, so one is not added twice.
        self._sources: dict[int, Path] = {}
        self._next = 0
        self.problem: str | None = None

    @property
    def attached(self) -> tuple[Attachment, ...]:
        return tuple(kept for _name, kept in self._slots.values() if kept is not None)

    @property
    def held(self) -> tuple[Attachment | str, ...]:
        """Every file in the order it was added: its kept copy, or its name
        while the service is still keeping it."""
        return tuple(
            name if kept is None else kept for name, kept in self._slots.values()
        )

    @property
    def waiting(self) -> tuple[str, ...]:
        """The names of the files the service is still keeping."""
        return tuple(name for name, kept in self._slots.values() if kept is None)

    def add(self, source: Path, name: str) -> None:
        self._add(source, name, written=False)

    def add_pasted(self, written: Path, name: str) -> None:
        """Add a picture the window wrote to hand over, and remove that file
        once the service has kept its copy or refused it."""
        self._add(written, name, written=True)

    def _add(self, source: Path, name: str, *, written: bool) -> None:
        self.problem = None
        if source in self._sources.values():
            self._changed()
            return

        def keep() -> Attachment | str:
            try:
                return self._keep(source, name)
            # The boundary to the service: whatever goes wrong there, the file
            # must stop waiting, or no question could go.
            except Exception as error:
                return f"{name}: {error}"
            finally:
                if written:
                    source.unlink(missing_ok=True)

        slot = self._next
        self._next += 1
        self._slots[slot] = (name, None)
        self._sources[slot] = source
        self._changed()
        self._background(keep, lambda kept: self._added(slot, kept))

    def not_here(self, name: str) -> None:
        """A file the person chose that is not on this computer."""
        self.problem = f"{name}: Attach a file on this computer"
        self._changed()

    def _added(self, slot: int, kept: Attachment | str) -> None:
        if isinstance(kept, str):
            self.problem = kept
            del self._slots[slot]
            del self._sources[slot]
        else:
            self._slots[slot] = (kept.name, kept)
        self._changed()

    def remove(self, attachment: Attachment) -> None:
        self.problem = None
        self._hold_only(lambda kept: kept != attachment)
        self._changed()

    def ready(self, *, busy: bool) -> bool:
        """Whether a question may go now. A message that waits while Osiris
        works carries its text alone, so pictures wait for it to answer."""
        if self.waiting:
            return False
        if busy and self._slots:
            self.problem = BUSY
            self._changed()
            return False
        return True

    def osiris_is(self, *, busy: bool) -> None:
        """Drop the word that pictures wait, once Osiris has answered."""
        if not busy and self.problem == BUSY:
            self.problem = None
            self._changed()

    def take(self) -> tuple[Attachment, ...]:
        """What goes with the question; the composer takes them only when
        none is waiting."""
        taken = self.attached
        self.problem = None
        self._hold_only(lambda kept: kept is None)
        return taken

    def _hold_only(self, wanted: Callable[[Attachment | None], bool]) -> None:
        self._slots = {
            slot: held for slot, held in self._slots.items() if wanted(held[1])
        }
        self._sources = {
            slot: source
            for slot, source in self._sources.items()
            if slot in self._slots
        }
