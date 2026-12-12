from typing import cast

from thoth.conversations import HistoryRead
from thoth.permissions import Answer
from thoth.way_in.client import Client
from thoth.way_in.history_read import encode_history_read
from thoth.way_in.route import Route
from thoth.way_in.service_cards import ServiceCards
from thoth.way_in.service_history import ServiceHistory
from thoth.way_in.service_reports import ServiceReports


def core_routes(
    client: Client, cards: ServiceCards, reports: ServiceReports
) -> dict[str, Route]:
    history = ServiceHistory(client, reports)
    return {
        "conversation.take_back": Route(history.take_back, (str, str)),
        "conversation.stop": Route(client.stop, (str | None,)),
        "conversation.go_back": Route(history.go_back, (str, str, int)),
        "history.load_history": Route(
            client.load_history,
            encode=lambda read: encode_history_read(
                cast(HistoryRead, read), client.history_statuses()
            ),
        ),
        "history.statuses": Route(client.history_statuses),
        "history.conversation": Route(
            client.conversation, (str,), encode=reports.encode_talk
        ),
        "history.open_past": Route(
            client.open_past, (str,), encode=reports.encode_talk
        ),
        "history.archive": Route(history.archive, (str,)),
        "history.delete": Route(history.delete, (str,)),
        "history.create_project": Route(history.create_project, (str, str)),
        "history.remove_project": Route(history.remove_project, (str,)),
        "cards.answer_approval": Route(cards.approval, (str, str, Answer, str)),
        "cards.answer_form": Route(
            cards.form, (str, str, dict[str, str | tuple[str, ...]])
        ),
        "cards.answer_admin": Route(cards.admin, (str, str | None, str)),
        "cards.expire_admin": Route(client.cards.expire_admin, (str,)),
        "cards.restore_waiting": Route(client.cards.restore_waiting, (str,)),
        "screen.live": Route(client.screen.live, encode=reports.encode_live),
        "screen.unread": Route(client.screen.unread),
        "engine.state": Route(client.engine.state),
    }
