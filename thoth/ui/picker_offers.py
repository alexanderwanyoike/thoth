"""What the message box's picker lists for where the Conversation runs: the
Project's files and connectors after @, the skills a session there can
load after /. What needs the Engine or the disk is gathered off the main
loop."""

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from thoth.picker import Entry, project_files
from thoth.way_in import Client, WorkspaceClient

if TYPE_CHECKING:
    # Only for the type checker: the application imports the window.
    from thoth.ui.drawer import Drawer


class OffersHost(Protocol):
    """What the picker's offers read of the application, each time, as the
    Engine's ports change on each connect."""

    def window(self) -> Drawer: ...

    @property
    def directory(self) -> Path: ...

    client: Client

    def background[T](
        self, work: Callable[[], T], done: Callable[[T], None]
    ) -> None: ...

    def programs(self) -> WorkspaceClient: ...


class PickerOffers:
    def __init__(self, host: OffersHost) -> None:
        self._host = host
        self._directory: Path | None = None
        #: What the picker lists, by the sign that opens it.
        self._offers: dict[str, list[Entry]] = {}

    def offered(self, sign: str) -> list[Entry]:
        return self._offers.get(sign, [])

    def refresh(self) -> None:
        """Gather what the picker lists for where the Conversation runs: the
        Project's files and connectors, and the skills a session there can
        load."""
        host = self._host
        directory = host.directory
        if directory != self._directory:
            self._directory = directory
            if self._offers:
                self._offers.clear()
                host.window().picker.refresh()
        workspace = host.programs()
        skill_jobs, connector_jobs = host.client.skills, host.client.connectors

        def gather() -> dict[str, list[Entry]]:
            files = workspace.files(directory)
            return {
                "@": project_files(directory, files)
                + connector_jobs.offered(directory),
                "/": skill_jobs.offered(directory),
            }

        def found(offers: dict[str, list[Entry]]) -> None:
            if host.directory == directory:
                self._offers = offers
                host.window().picker.refresh()

        host.background(gather, found)
