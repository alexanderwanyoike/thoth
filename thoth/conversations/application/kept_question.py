from contextlib import suppress
from dataclasses import replace

from thoth.conversations.ports import KeptCopies
from thoth.engine import Question


def kept_question(question: Question, copies: KeptCopies) -> Question:
    """``question`` with each attachment swapped for Thoth's own copy, so a
    sender cannot name another file for the Engine to read."""
    return replace(
        question,
        attachments=tuple(copies.kept_copy(sent) for sent in question.attachments),
    )


def keep_sent(
    copies: KeptCopies, session: str, message: str, question: Question
) -> None:
    """Keep a sent question's copies with its Conversation, if it has any.

    The Engine already has the question, so a copy that cannot be kept costs
    only its picture in the past Conversation: it must not make the question
    look unsent, or the person sends it twice."""
    if question.attachments:
        with suppress(OSError):
            copies.sent(session, message, question.attachments)
