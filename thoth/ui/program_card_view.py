"""What a Program's card shows, decided without GTK."""

from dataclasses import dataclass

from osiris.programs.programs import State

from thoth.programs import ProgramState


@dataclass(frozen=True)
class ProgramCardView:
    #: "Install" or "Update"; None when the latest commit is installed.
    install: str | None
    actions_on: bool
    busy: str | None
    problem: str | None


def card_view(installed: State, state: ProgramState) -> ProgramCardView:
    install = {State.NOT_INSTALLED: "Install", State.OUT_OF_DATE: "Update"}
    return ProgramCardView(
        install=install.get(installed),
        actions_on=state.busy is None,
        busy=state.busy,
        problem=state.problem,
    )
