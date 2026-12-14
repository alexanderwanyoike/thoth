"""A Screen shows a Conversation the service has not loaded."""

from types import SimpleNamespace

from tests.gtk.test_socket_transport import pump_until
from thoth.conversations import Conversation
from thoth.engine import EngineNotFound
from thoth.way_in.service_reports import ServiceReports


def reports(open_past):
    sent: list[tuple[str, dict, frozenset[str] | None]] = []
    client = SimpleNamespace(
        conversation=lambda _session: None,
        open_past=open_past,
        engine=SimpleNamespace(state=lambda: SimpleNamespace(connected=True)),
    )
    found = ServiceReports(
        client, lambda *message: sent.append(message), lambda _: frozenset()
    )
    return found, sent


def test_a_past_conversation_not_loaded_is_loaded_and_sent() -> None:
    """After a restart the service holds only the running Conversations; a
    Screen that shows an older one must not be told it was deleted."""

    def open_past(session):
        talk = Conversation(session=session)
        talk.asked("earlier").answer = "kept"
        return talk

    subject, sent = reports(open_past)
    subject.show("screen_1", "ses_old")
    assert pump_until(lambda: bool(sent))
    method, params, scope = sent[0]
    assert method == "Snapshot"
    assert params["snapshot"]["turns"][0]["answer"] == "kept"
    assert scope == frozenset({"screen_1"})


def test_a_conversation_the_engine_no_longer_has_is_removed() -> None:
    def open_past(_session):
        raise EngineNotFound("HTTP 404: no such session")

    subject, sent = reports(open_past)
    subject.show("screen_1", "ses_gone")
    assert pump_until(lambda: bool(sent))
    assert sent[0][0] == "Removed"


def test_a_hidden_screen_does_not_load_and_so_read_a_conversation() -> None:
    """Opening a past Conversation marks it read and withdraws its notice; a
    Screen with its drawer closed has not seen the answer yet."""
    opened: list[str] = []
    subject, sent = reports(lambda session: opened.append(session))
    subject.show("screen_1", "ses_old", visible=False)
    assert opened == []
    assert sent == []
