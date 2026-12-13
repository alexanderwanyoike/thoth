import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import get_ident

from tests.gtk.test_engine_link import given
from tests.gtk.test_socket_transport import pump_until
from tests.same_copies import NO_SHOWN
from tests.test_harness import harness
from thoth.conversations import Conversation, Hearing, Opened, Queued, Sent
from thoth.engine import (
    Action,
    Attachment,
    FormAsked,
    FormField,
    Question,
    Reply,
    Text,
    ToolRequested,
)
from thoth.glib_loop import MainLoopReports, on_main_loop
from thoth.permissions import Answer, Asking
from thoth.picker import Entry, Reference
from thoth.way_in.peer_lifecycle import PeerLifecycle
from thoth.way_in.socket_client import SocketClient
from thoth.way_in.socket_dispatch import SocketDispatch
from thoth.way_in.socket_server import SocketServer

REVIEW = Reference(Entry("skill", "review", "review", ""), start=0, end=7)
SHOT = Attachment("a1", "image/png", "shot.png", Path("/kept/a1"), 2048)


def queue_and_withdraw(call, screen, conversation, asking, service_parts):
    service, engine = service_parts
    call(screen.queue, conversation, Question("follow up", (REVIEW,), (SHOT,)))
    assert pump_until(lambda: len(asking) == 3)
    assert asking[-1] == Queued(conversation, "msg_2", "follow up")
    call(screen.send_now, conversation, Question("now", (REVIEW,), (SHOT,)))
    assert pump_until(lambda: len(asking) == 4)
    assert asking[-1] == Queued(conversation, "msg_3", "now")
    call(screen.take_back, "ses_1", "msg_2")
    assert engine.withdrawn == [("ses_1", "msg_2")]
    # The ask before these carried the same reference.
    assert engine.referenced == [("ses_1", (REVIEW,))] * 3
    assert engine.pictures == [("ses_1", (SHOT,))] * 3
    assert [message.message for message in conversation.waiting] == ["msg_3"]
    assert [message.message for message in service.conversation("ses_1").waiting] == [
        "msg_3"
    ]


def ask_with_a_picture(call, screen, asking, service_parts):
    service, engine = service_parts
    conversation = Conversation()
    turn = conversation.asked("hello")
    call(screen.ask, conversation, turn, Question("hello", (REVIEW,), (SHOT,)))
    assert pump_until(lambda: len(asking) == 2)
    assert asking == [Opened(conversation, "ses_1"), Sent(turn, "msg_1", (SHOT,))]
    assert engine.sent == [("ses_1", "hello")]
    assert call(screen.conversation, "ses_1") is conversation
    assert service.conversation("ses_1").turns[-1].attachments == (SHOT,)
    # Where the service kept them, so the Screen's turn can show them.
    assert turn.attachments == (SHOT,)
    return conversation


def test_screen_lists_reads_asks_streams_stops_and_answers_cards_on_box_socket(
    tmp_path,
):
    subject, engine, _files = harness()
    reports = MainLoopReports()
    owner = get_ident()
    report_threads = []
    reports.subscribe(lambda _: report_threads.append(get_ident()))
    service = given(harness=subject, reports=reports).client
    path = tmp_path / "box.sock"
    dispatch = SocketDispatch(
        service,
        lambda method, params, scope: server.notify(method, params, scope=scope),
        presence=lambda _screen, session, visible: service.screen.show(
            session, visible=visible
        ),
    )
    server = SocketServer(
        path,
        os.getuid(),
        dispatch.call,
        lifecycle=PeerLifecycle(dispatch.connected, dispatch.disconnected),
    )
    screen = SocketClient(path, on_main_loop, home=tmp_path)
    changes, asking = [], []
    screen.subscribe_changes(changes.append)
    screen.subscribe_asking(asking.append)
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:

            def call(work, *args):
                future = worker.submit(work, *args)
                assert pump_until(future.done)
                return future.result()

            call(screen.engine.start)
            assert [past.session for past in call(screen.load_history).pasts] == [
                "ses_1"
            ]
            conversation = ask_with_a_picture(call, screen, asking, (service, engine))

            call(lambda: screen.screen.show("ses_1", visible=True))
            queue_and_withdraw(call, screen, conversation, asking, (service, engine))

            hearing = Hearing(subject, reports, NO_SHOWN)
            hearing.heard(Text("ses_1", "hello back"))
            assert pump_until(lambda: Text("ses_1", "hello back") in changes)
            assert conversation.turns[-1].answer == "hello back"
            hearing.heard(ToolRequested("ses_1", "req_1", Action.COMMAND, ("ls",)))
            assert pump_until(
                lambda: any(isinstance(change, Asking) for change in changes)
            )
            approval = next(change for change in changes if isinstance(change, Asking))
            call(screen.cards.answer_approval, approval, Answer.ONCE, "")
            assert engine.replies == [("ses_1", "req_1", Reply.ONCE, "")]
            assert set(report_threads) == {owner}
            form = FormAsked(
                "ses_1",
                "form_1",
                (FormField("name", "Name", "What name?", custom=True),),
            )
            hearing.heard(form)
            assert pump_until(lambda: form in changes)
            call(screen.cards.answer_form, form, {"name": "Timer"})
            assert engine.forms_answered == [("ses_1", "form_1", {"name": "Timer"})]
            call(screen.stop, "ses_1")
            assert engine.stopped == ["ses_1"]
    finally:
        screen.close()
        server.close()


def test_a_question_waiting_for_engine_connection_does_not_block_peers(tmp_path):
    from osiris.platform import FakeFileSystem

    from tests.test_harness import HOME, FakeEngine, asking_the_person
    from thoth.bootstrap.not_connected import NotConnected
    from thoth.harness import Harness
    from thoth.log import HarnessLog
    from thoth.way_in.rpc_client import RpcClient
    from thoth.way_in.wire_value import arguments

    subject = Harness(
        NotConnected().engine,
        directory=HOME,
        policy=asking_the_person(HarnessLog(FakeFileSystem(), HOME / "log.jsonl")),
        connected=False,
    )
    engine = FakeEngine()
    service = given(harness=subject).client
    path = tmp_path / "box.sock"
    dispatch = SocketDispatch(
        service,
        lambda method, params, scope: server.notify(method, params, scope=scope),
        presence=lambda _screen, session, visible: service.screen.show(
            session, visible=visible
        ),
    )
    server = SocketServer(
        path,
        os.getuid(),
        dispatch.call,
        lifecycle=PeerLifecycle(dispatch.connected, dispatch.disconnected),
    )
    reports = []
    first = RpcClient(path, lambda method, params: reports.append((method, params)))
    second = RpcClient(path, lambda *_: None)
    try:
        with ThreadPoolExecutor(max_workers=2) as worker:

            def remote(work, *args):
                result = worker.submit(work, *args)
                assert pump_until(result.done)
                return result.result()

            remote(first.start)
            ask = worker.submit(
                first.call,
                "conversation.ask",
                arguments(None, None, "hello", (), (), "token"),
            )
            assert pump_until(
                lambda: any(peer._pending_calls for peer in server._peers.values())
            )
            try:
                remote(second.start)
                assert not ask.done()
                assert (
                    remote(second.call, "engine.state", arguments())["type"]
                    == "engine_state"
                )
            finally:
                subject.reconnect(engine, restarted=True)
            assert pump_until(ask.done)
            ask.result()
            assert [
                params["event"] for method, params in reports if method == "Asking"
            ] == ["opened", "sent"]
            assert engine.sent == [("ses_1", "hello")]
    finally:
        first.close()
        second.close()
        server.close()
