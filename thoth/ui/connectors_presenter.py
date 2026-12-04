"""What the Connectors page says, decided without GTK (#155). What a
connector is and how its state is said are decided in thoth/connectors.py."""

from dataclasses import dataclass

from thoth.connectors import Connector, State, said_of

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
