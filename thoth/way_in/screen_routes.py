from pathlib import Path

from thoth.engine import ModelRef, Opening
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
            lambda session, folder, model, text, refs, token: questions.ask(
                session, Opening(folder, model), text, refs, (screen, token)
            ),
            (
                str | None,
                Path | None,
                ModelRef | None,
                str,
                tuple[Reference, ...],
                str,
            ),
        ),
        "conversation.queue": Route(
            lambda session, text, refs, token: questions.queue(
                session, text, refs, (screen, token)
            ),
            (str, str, tuple[Reference, ...], str),
        ),
        "conversation.send_now": Route(
            lambda session, text, refs, token: questions.send_now(
                session, text, refs, (screen, token)
            ),
            (str, str, tuple[Reference, ...], str),
        ),
    }
