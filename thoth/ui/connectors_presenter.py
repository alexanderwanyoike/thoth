"""What the Connectors page says, decided without GTK (#155). What a
connector is and how its state is said are decided in thoth/connectors.py."""

import shlex
from dataclasses import dataclass, replace

from thoth.connectors import OWN_SERVERS, Connector, State, connector_of, said_of

#: The longest state shown whole, in characters: "Needs signing in".
SHORT = 16


@dataclass(frozen=True)
class StateView:
    words: str
    tone: str
    #: Cut at the end, as it is longer than SHORT; shown whole on hover.
    cut: bool
    #: The integration to sign in through, when it needs one and can.
    sign_in: str | None


def state_view(
    connector: Connector, state: State | None, *, can_sign_in: bool
) -> StateView:
    # Switched off here, it is off before the Engine has reloaded.
    shown = state if connector.on else State("disabled")
    words, tone = said_of(shown)
    needs = (
        shown is not None
        and shown.status == "needs_auth"
        and bool(shown.integration)
        and can_sign_in
    )
    return StateView(
        words,
        tone,
        len(words) > SHORT,
        shown.integration if needs and shown is not None else None,
    )


def settling(connectors: list[Connector], states: dict[str, State]) -> bool:
    """Whether a server in use has not reported yet or is still starting."""
    return any(
        connector.on
        and (
            states.get(connector.name) is None
            or states[connector.name].status == "pending"
        )
        for connector in connectors
    )


#: Why the form cannot be saved.
NAME_TAKEN = "Osiris uses that name for its own tools; give this one another."
INCOMPLETE = (
    "Give it a name, and the command that starts it or the web address it answers at."
)
#: Why a server could not be kept.
NOT_KEPT = (
    "Your opencode config has comments in it, so Osiris leaves it for you to "
    "edit by hand."
)


def form_result(name: str, typed: str, *, editing: Connector | None) -> Connector | str:
    """The server the form describes, or why it cannot be saved. One being
    changed keeps whether it is on."""
    if name.strip() in OWN_SERVERS:
        return NAME_TAKEN
    connector = connector_of(name, typed)
    if connector is None:
        return INCOMPLETE
    return replace(connector, on=editing.on) if editing is not None else connector


def reach_of(connector: Connector) -> str:
    """How the server is reached, as the person would type it."""
    return shlex.join(connector.command) if connector.command else connector.url
