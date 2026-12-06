from pathlib import Path
from typing import cast

from thoth.conversations import HistoryRead
from thoth.permissions import Answer
from thoth.picker import Reference
from thoth.way_in.client import Client
from thoth.way_in.history_read import encode_history_read
from thoth.way_in.route import Route
from thoth.way_in.service_cards import ServiceCards
from thoth.way_in.service_questions import ServiceQuestions


def core_routes(
    client: Client, questions: ServiceQuestions, cards: ServiceCards
) -> dict[str, Route]:
    return {
        "conversation.ask": Route(
            questions.ask, (str | None, Path | None, str, tuple[Reference, ...], str)
        ),
        "conversation.queue": Route(
            questions.queue, (str, str, tuple[Reference, ...], str)
        ),
        "conversation.send_now": Route(
            questions.send_now, (str, str, tuple[Reference, ...], str)
        ),
        "conversation.take_back": Route(client.take_back, (str, str)),
        "conversation.stop": Route(client.stop, (str | None,)),
        "conversation.go_back": Route(client.go_back, (str, str, int)),
        "history.load_history": Route(
            client.load_history,
            encode=lambda read: encode_history_read(
                cast(HistoryRead, read), client.history_statuses()
            ),
        ),
        "history.statuses": Route(client.history_statuses),
        "history.conversation": Route(client.conversation, (str,)),
        "history.open_past": Route(client.open_past, (str,)),
        "history.archive": Route(client.archive, (str,)),
        "history.delete": Route(client.delete, (str,)),
        "cards.answer_approval": Route(cards.approval, (str, str, Answer, str)),
        "cards.answer_form": Route(
            cards.form, (str, str, dict[str, str | tuple[str, ...]])
        ),
        "cards.answer_admin": Route(client.cards.answer_admin, (str, str | None)),
        "cards.expire_admin": Route(client.cards.expire_admin, (str,)),
        "cards.restore_waiting": Route(client.cards.restore_waiting, (str,)),
        "screen.show": Route(
            lambda session, visible: client.screen.show(session, visible=visible),
            (str | None, bool),
        ),
        "screen.live": Route(client.screen.live),
        "screen.unread": Route(client.screen.unread),
        "engine.state": Route(client.engine.state),
    }
