"""What the service makes live when the Engine connects."""

from types import SimpleNamespace

import pytest

pytest.importorskip("gi")


def test_the_service_restores_only_the_conversations_still_running() -> None:
    """Reading every past Conversation held the Engine's events and the socket
    for as long as it took; a card waits only in a running answer."""
    from thoth.bootstrap.runtime import restore_live

    read: list[object] = []
    recovery = SimpleNamespace(
        restore=lambda: read.append("every past Conversation"),
        restore_sessions=lambda sessions: read.append(frozenset(sessions)),
    )
    harness = SimpleNamespace(
        active_sessions=lambda: frozenset({"ses_running"}),
        restore_running=lambda active: active,
    )
    details = SimpleNamespace(restore_running=lambda _active, *, restarted: ())
    restore_live(
        recovery, harness, details, SimpleNamespace(restarted=False), lambda _: None
    )
    assert read == [frozenset({"ses_running"})]
