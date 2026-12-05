"""What a Program's card shows, decided without GTK."""

from dataclasses import dataclass

from thoth.programs import Installed, ProgramState


@dataclass(frozen=True)
class ProgramCardView:
    #: "Install" or "Update"; None when the latest commit is installed.
    install: str | None
    actions_on: bool
    busy: str | None
    problem: str | None


def card_view(installed: Installed, state: ProgramState) -> ProgramCardView:
    install = {Installed.NOT_INSTALLED: "Install", Installed.OUT_OF_DATE: "Update"}
    return ProgramCardView(
        install=install.get(installed),
        actions_on=state.busy is None,
        busy=state.busy,
        problem=state.problem,
    )
