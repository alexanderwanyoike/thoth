from types import SimpleNamespace

from thoth.permissions import Allowed
from thoth.way_in.in_process_auto_mode import InProcessAutoMode


def test_auto_mode_reads_the_saved_setting() -> None:
    client = InProcessAutoMode(
        SimpleNamespace(auto_mode=lambda: True), SimpleNamespace(), lambda _: None
    )
    assert client.enabled()


def test_auto_mode_keeps_the_choice() -> None:
    calls = []
    client = InProcessAutoMode(
        SimpleNamespace(),
        SimpleNamespace(keep=lambda *, on: calls.append(on)),
        lambda _: None,
    )
    client.keep(on=True)
    assert calls == [True]


def test_freeing_waiting_cards_reports_the_decisions_from_the_service() -> None:
    decision = Allowed("ses_1", "read", ("notes",))
    received = []
    client = InProcessAutoMode(
        SimpleNamespace(), SimpleNamespace(free=lambda: [decision]), received.append
    )
    client.free()
    assert received == [decision]
