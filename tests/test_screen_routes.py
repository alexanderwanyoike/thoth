"""The routes a screen calls, from the wire to the service."""

from pathlib import Path
from typing import cast

from thoth.engine import ModelRef, Opening
from thoth.way_in.screen_routes import screen_routes
from thoth.way_in.screen_subscriptions import ScreenSubscriptions
from thoth.way_in.service_questions import ServiceQuestions
from thoth.way_in.wire_value import arguments


class Questions:
    def __init__(self) -> None:
        self.asked: list[tuple[object, ...]] = []

    def ask(self, *args: object) -> None:
        self.asked.append(args)


def test_a_question_from_a_screen_opens_where_and_on_what_it_names() -> None:
    questions = Questions()
    routes = screen_routes(
        "screen_1",
        cast(ScreenSubscriptions, object()),
        cast(ServiceQuestions, questions),
    )
    chosen = ModelRef("anthropic", "claude-opus-5-5")
    routes["conversation.ask"].invoke(
        arguments(None, Path("/home/tester/Code/app"), chosen, "hi", (), "token")
    )
    assert questions.asked == [
        (
            None,
            Opening(Path("/home/tester/Code/app"), chosen),
            "hi",
            (),
            ("screen_1", "token"),
        )
    ]
