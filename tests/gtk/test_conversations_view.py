from concurrent.futures import ThreadPoolExecutor
from threading import get_ident

from tests.gtk.test_socket_transport import pump_until
from thoth.conversations import Conversation
from thoth.ui.main_loop import on_main_loop
from thoth.way_in.conversations_view import ConversationsView


def test_projection_changes_from_worker_are_applied_on_the_screen_loop() -> None:
    owner = get_ident()
    delivered = []

    def dispatch(work):
        def record():
            delivered.append(get_ident())
            work()

        on_main_loop(record)

    view = ConversationsView(dispatch)
    first = Conversation(session="ses_1")
    view.keep(first)
    snapshot = Conversation(session="ses_1")
    snapshot.asked("new question")
    with ThreadPoolExecutor(max_workers=1) as worker:
        updated = worker.submit(view.keep, snapshot)
        assert pump_until(updated.done)
        assert updated.result() is first
        assert first.turns[0].question == "new question"
        assert delivered == [owner]
