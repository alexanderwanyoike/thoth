"""What the message box's picker lists for where the Conversation runs: the
Project's files and connectors after @, the skills a session there can
load after /. What needs the Engine or the disk is gathered off the main
loop."""

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from thoth.harness import Harness
from thoth.history import project_program
from thoth.picker import Entry, project_files
from thoth.programs import NoSuchProgram, ProgramCatalog
from thoth.tools import Servers, Skills
from thoth.ui.tool_work import ConnectorWork, SkillWork

if TYPE_CHECKING:
    # Only for the type checker: the application imports the window.
    from thoth.ui.drawer import Drawer


class OffersHost(Protocol):
    """What the picker's offers read of the application, each time, as the
    Engine's ports change on each connect."""

    def window(self) -> Drawer:
        """The window, which exists once the application has started."""
        ...

    harness: Harness
    home: Path
    skills: Skills
    servers: Servers
    skill_jobs: SkillWork
    connector_jobs: ConnectorWork

    def background[T](
        self, work: Callable[[], T], done: Callable[[T], None]
    ) -> None: ...

    def programs(self) -> ProgramCatalog: ...


class PickerOffers:
    def __init__(self, host: OffersHost) -> None:
        self._host = host
        #: What the picker lists, by the sign that opens it.
        self._offers: dict[str, list[Entry]] = {}

    def offered(self, sign: str) -> list[Entry]:
        return self._offers.get(sign, [])

    def refresh(self) -> None:
        """Gather what the picker lists for where the Conversation runs: the
        Project's files and connectors, and the skills a session there can
        load."""
        host = self._host
        directory = host.harness.directory
        here = project_program(directory, host.home)
        programs, skills, servers = host.programs(), host.skills, host.servers
        skill_jobs, connector_jobs = host.skill_jobs, host.connector_jobs

        def gather() -> dict[str, list[Entry]]:
            try:
                files = programs.files(here) if here else []
            except NoSuchProgram:
                # A folder in ~/Code the person made themselves.
                files = []
            return {
                "@": project_files(directory, files)
                + connector_jobs.offered(servers, directory),
                "/": skill_jobs.offered(skills, directory),
            }

        def found(offers: dict[str, list[Entry]]) -> None:
            if host.harness.directory == directory:
                self._offers = offers
                host.window().picker.refresh()

        host.background(gather, found)
