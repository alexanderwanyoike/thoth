"""The window keeps some service reads for a short time, so a switch does not
wait on the socket. A kept read must never hide a change for longer."""

from collections.abc import Callable

import pytest

from thoth.programs import ProgramState

pytest.importorskip("gi")


class _Service:
    """A socket that answers each method from ``replies`` and counts calls."""

    def __init__(self, replies: dict[str, Callable[[], object]]) -> None:
        self.replies = replies
        self.calls: list[str] = []

    def call(self, method: str, _params: object, *, timeout: float) -> object:
        from thoth.way_in.wire_value import encode_value

        self.calls.append(method)
        return encode_value(self.replies[method]())


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    now = [1000.0]
    monkeypatch.setattr("time.monotonic", lambda: now[0])
    return now


def test_a_kept_program_state_is_read_again_once_it_is_old(
    clock: list[float],
) -> None:
    """The service lets go of a launch its Screen never answered only when it
    is asked for the state. Kept for ever, the card stayed on Building."""
    from thoth.way_in.socket_programs import SocketPrograms

    states = [ProgramState(busy="Building…")]
    service = _Service({"programs.state": lambda: states[0]})
    programs = SocketPrograms(service)
    assert programs.state("timer").busy == "Building…"
    states[0] = ProgramState()
    clock[0] += 60
    assert programs.state("timer").busy is None


def test_fixing_a_program_reads_its_state_again(clock: list[float]) -> None:
    """The fix clears the problem before the change reaches the window."""
    from thoth.way_in.socket_programs import SocketPrograms

    states = [ProgramState(problem="It broke")]
    service = _Service(
        {"programs.state": lambda: states[0], "programs.fix": lambda: "Fix it"}
    )
    programs = SocketPrograms(service)
    assert programs.state("timer").problem == "It broke"
    states[0] = ProgramState()
    programs.fix("timer", "Timer")
    assert programs.state("timer").problem is None


@pytest.mark.parametrize(
    ("change", "args"),
    [
        ("connect_key", ("provider", "test-key")),
        ("finish_sign_in", ("provider", "attempt", "code")),
    ],
)
def test_connecting_an_account_reads_the_model_settings_again(
    clock: list[float], change: str, args: tuple[str, ...]
) -> None:
    """A new account can change the models the person has, so the window
    must not show the settings it kept from before."""
    from thoth.engine import ModelRef
    from thoth.settings import Models
    from thoth.way_in.socket_accounts import SocketAccounts

    settings = [Models(None, None)]
    service = _Service(
        {"accounts.settings": lambda: settings[0], f"accounts.{change}": lambda: None}
    )
    accounts = SocketAccounts(service)
    assert accounts.settings() == Models(None, None)
    settings[0] = Models(ModelRef("provider", "model"), None)
    getattr(accounts, change)(*args)
    assert accounts.settings() == settings[0]
