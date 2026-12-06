import os
from concurrent.futures import ThreadPoolExecutor

from tests.gtk.test_engine_link import given
from tests.gtk.test_socket_transport import pump_until
from tests.test_harness import harness
from thoth.conversations import Conversation, Hearing, Opened, Sent
from thoth.engine import Action, FormAsked, FormField, Reply, Text, ToolRequested
from thoth.permissions import Answer, Asking
from thoth.ui.main_loop import MainLoopReports, on_main_loop
from thoth.way_in.socket_client import SocketClient
from thoth.way_in.socket_dispatch import SocketDispatch
from thoth.way_in.socket_server import SocketServer


def test_screen_lists_reads_asks_streams_stops_and_answers_cards_on_box_socket(
    tmp_path,
):
    subject, engine, _files = harness()
    reports = MainLoopReports()
    service = given(harness=subject, reports=reports).client
    path = tmp_path / "box.sock"
    dispatch = SocketDispatch(
        service, lambda method, params: server.notify(method, params)
    )
    server = SocketServer(path, os.getuid(), dispatch.call)
    screen = SocketClient(path, on_main_loop)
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
            conversation = Conversation()
            turn = conversation.asked("hello")
            call(screen.ask, conversation, turn, ())
            assert pump_until(lambda: len(asking) == 2)
            assert asking == [Opened(conversation, "ses_1"), Sent(turn, "msg_1")]
            assert engine.sent == [("ses_1", "hello")]
            assert call(screen.conversation, "ses_1") is conversation

            hearing = Hearing(subject, reports)
            hearing.heard(Text("ses_1", "hello back"))
            assert pump_until(lambda: bool(changes))
            assert changes[-1] == Text("ses_1", "hello back")
            assert conversation.turns[-1].answer == "hello back"
            hearing.heard(ToolRequested("ses_1", "req_1", Action.COMMAND, ("ls",)))
            assert pump_until(lambda: isinstance(changes[-1], Asking))
            call(screen.cards.answer_approval, changes[-1], Answer.ONCE, "")
            assert engine.replies == [("ses_1", "req_1", Reply.ONCE, "")]
            form = FormAsked(
                "ses_1",
                "form_1",
                (FormField("name", "Name", "What name?", custom=True),),
            )
            hearing.heard(form)
            assert pump_until(lambda: changes[-1] == form)
            call(screen.cards.answer_form, form, {"name": "Timer"})
            assert engine.forms_answered == [("ses_1", "form_1", {"name": "Timer"})]
            call(screen.stop, "ses_1")
            assert engine.stopped == ["ses_1"]
    finally:
        screen.close()
        server.close()
