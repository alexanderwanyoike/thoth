"""The service's side of a Screen's question."""

from pathlib import Path
from types import SimpleNamespace

from thoth.conversations import Conversation
from thoth.engine import Attachment, Question
from thoth.way_in.service_questions import ServiceQuestions


def test_the_services_turn_takes_no_pictures_a_screen_only_claims() -> None:
    """Only Ask's report, from the store's own copies, may give the service's
    turn its pictures: a sender must not name a file for every Screen."""
    claimed = Attachment("a1", "image/png", "x.png", Path("/etc/shadow"), 4)
    conversation = Conversation(session="ses_1")
    questions = ServiceQuestions(SimpleNamespace(), lambda *_: None, lambda _: None)

    turn = questions._prepare(
        conversation, Question("what is this?", (), (claimed,)), ("screen1", "token")
    )

    assert turn.attachments == ()
