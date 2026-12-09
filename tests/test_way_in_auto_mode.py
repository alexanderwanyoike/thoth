from types import SimpleNamespace

from thoth.permissions import Allowed
from thoth.way_in.in_process_auto_mode import InProcessAutoMode


def test_auto_mode_reads_the_saved_setting() -> None:
    client = InProcessAutoMode(
        SimpleNamespace(auto_mode=lambda: True),
        SimpleNamespace(),
        lambda _: None,
        lambda work: work(),
    )
    assert client.enabled()


def test_one_auto_mode_call_keeps_the_choice_and_starts_both_jobs() -> None:
    decision = Allowed("ses_1", "read", ("notes",))
    kept, received, restarted, pending = [], [], [], []
    jobs = SimpleNamespace(
        keep=lambda *, on: kept.append(on),
        free=lambda: [decision],
        restart=lambda: restarted.append(True),
    )
    client = InProcessAutoMode(SimpleNamespace(), jobs, received.append, pending.append)
    client.set(on=True)
    assert kept == [True]
    assert len(pending) == 2
    assert received == restarted == []
    for job in pending:
        job()
    assert received == [decision]
    assert restarted == [True]
