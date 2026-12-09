"""How long the window waits for the service to build a Program."""

from types import SimpleNamespace

import pytest

pytest.importorskip("gi")


def test_trying_or_installing_waits_as_long_as_a_build_can_take() -> None:
    """The service builds before it answers. With the usual 30 s wait, a
    longer build left the window with no plan and the card stuck."""
    from thoth.way_in.socket_programs import SocketPrograms

    waited: dict[str, float] = {}

    def call(method, _params, *, timeout):
        waited[method] = timeout
        return None

    programs = SocketPrograms(SimpleNamespace(call=call))
    programs.try_program("timer")
    programs.install("timer")
    assert waited["programs.try_program"] >= 15 * 60
    assert waited["programs.install"] >= 15 * 60
