"""What the Connectors page says, decided without GTK (#155)."""

from __future__ import annotations

import pytest

from thoth.connectors import Connector, State
from thoth.ui.connectors_presenter import (
    INCOMPLETE,
    NAME_TAKEN,
    StateView,
    form_result,
    reach_of,
    settling,
    state_view,
)

SEARCH = Connector("search", url="https://search.example/mcp")


@pytest.mark.parametrize(
    ("connector", "state", "view"),
    [
        (SEARCH, State("connected"), StateView("Connected", "success", False, None)),
        (
            Connector("search", url="https://search.example/mcp", on=False),
            State("connected"),
            StateView("Off", "muted", False, None),
        ),
        (
            SEARCH,
            State("needs_auth", integration="mcp-search"),
            StateView("Needs signing in", "warning", False, "mcp-search"),
        ),
        (
            SEARCH,
            State("failed", error="connection refused"),
            StateView("Failed: connection refused", "danger", True, None),
        ),
        (
            Connector("search", url="https://search.example/mcp", on=False),
            State("needs_auth", integration="mcp-search"),
            StateView("Off", "muted", False, None),
        ),
    ],
)
def test_a_servers_state_says_how_it_is_and_what_can_be_done(
    connector: Connector, state: State, view: StateView
) -> None:
    """Switched off here, it is off before the Engine has reloaded; a state
    longer than "Needs signing in" is cut, and shown whole on hover."""
    assert state_view(connector, state, can_sign_in=True) == view


def test_a_server_needing_a_sign_in_offers_none_where_signing_in_cannot_start() -> None:
    needs = State("needs_auth", integration="mcp-search")

    assert state_view(SEARCH, needs, can_sign_in=False).sign_in_through is None


@pytest.mark.parametrize(
    ("states", "still"),
    [
        ({"search": State("pending")}, True),
        ({}, True),
        ({"search": State("connected")}, False),
        ({"search": State("failed")}, False),
    ],
)
def test_the_page_asks_again_while_a_server_it_uses_is_still_settling(
    states: dict[str, State], *, still: bool
) -> None:
    """One the Engine has not reported yet is settling too."""
    assert settling([SEARCH], states) is still


def test_a_server_switched_off_is_not_waited_for() -> None:
    off = Connector("search", url="https://search.example/mcp", on=False)

    assert settling([off], {}) is False


def test_only_a_server_in_use_keeps_the_page_waiting() -> None:
    off = Connector("files", command=("files-server",), on=False)

    assert (
        settling(
            [off, SEARCH], {"files": State("pending"), "search": State("connected")}
        )
        is False
    )


@pytest.mark.parametrize(
    ("name", "typed", "result"),
    [
        ("osiris", "https://x.example/mcp", NAME_TAKEN),
        ("osiris", "", NAME_TAKEN),
        ("osiris_harness", "https://x.example/mcp", NAME_TAKEN),
        ("search", "", INCOMPLETE),
        ("", "https://x.example/mcp", INCOMPLETE),
        ("search", "https://search.example/mcp", SEARCH),
    ],
)
def test_the_form_makes_a_server_or_says_why_it_cannot(
    name: str, typed: str, result: Connector | str
) -> None:
    assert form_result(name, typed, editing=None) == result


def test_a_server_changed_in_the_form_keeps_whether_it_is_on() -> None:
    off = Connector("search", url="https://old.example/mcp", on=False)

    changed = form_result("search", "https://search.example/mcp", editing=off)

    assert changed == Connector("search", url="https://search.example/mcp", on=False)


@pytest.mark.parametrize(
    ("connector", "typed"),
    [
        (SEARCH, "https://search.example/mcp"),
        (Connector("files", command=("npx", "server files")), "npx 'server files'"),
        (Connector("empty"), ""),
    ],
)
def test_a_server_is_shown_as_the_person_would_type_it(
    connector: Connector, typed: str
) -> None:
    assert reach_of(connector) == typed
