from pathlib import Path

from thoth.engine import Attachment, Question
from thoth.picker import Reference
from thoth.way_in.route import Route
from thoth.way_in.screen_subscriptions import ScreenSubscriptions
from thoth.way_in.service_questions import ServiceQuestions


def screen_routes(
    screen: str, subscriptions: ScreenSubscriptions, questions: ServiceQuestions
) -> dict[str, Route]:
    return {
        "screen.show": Route(
            lambda session, visible: subscriptions.show(screen, session, visible),
            (str | None, bool),
        ),
        "conversation.ask": Route(
            lambda session, folder, text, refs, attached, token: questions.ask(
                session, folder, Question(text, refs, attached), (screen, token)
            ),
            (
                str | None,
                Path | None,
                str,
                tuple[Reference, ...],
                tuple[Attachment, ...],
                str,
            ),
        ),
        "conversation.queue": Route(
            lambda session, text, refs, attached, token: questions.queue(
                session, Question(text, refs, attached), (screen, token)
            ),
            (str, str, tuple[Reference, ...], tuple[Attachment, ...], str),
        ),
        "conversation.send_now": Route(
            lambda session, text, refs, attached, token: questions.send_now(
                session, Question(text, refs, attached), (screen, token)
            ),
            (str, str, tuple[Reference, ...], tuple[Attachment, ...], str),
        ),
    }
