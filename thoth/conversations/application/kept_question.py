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
