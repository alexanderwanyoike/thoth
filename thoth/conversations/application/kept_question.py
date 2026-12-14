from dataclasses import replace

from thoth.conversations.ports import KeptCopies
from thoth.engine import Attachment, Question


def kept_question(
    question: Question, copies: KeptCopies, session: str | None
) -> Question:
    """``question`` with each attachment swapped for Thoth's own copy, so a
    sender cannot name another file for the Engine to read."""
    return replace(
        question,
        attachments=tuple(
            copies.kept_copy(sent, session) for sent in question.attachments
        ),
    )


def keep_sent(
    copies: KeptCopies, session: str, message: str, question: Question
) -> tuple[Attachment, ...]:
    """Keep a sent question's copies with its Conversation, if it has any, and
    give back where they are.

    The Engine already has the question, so a copy that cannot be kept costs
    only its picture in the past Conversation: it must not make the question
    look unsent, or the person sends it twice."""
    if not question.attachments:
        return ()
    try:
        return copies.sent(session, message, question.attachments)
    except OSError:
        return question.attachments
