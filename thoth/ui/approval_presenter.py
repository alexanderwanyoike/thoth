"""What the approval card shows and what an answer on it means, decided
without GTK."""

from dataclasses import dataclass

from thoth.activity import Step
from thoth.detail import Detail, detail
from thoth.permissions import Answer


@dataclass(frozen=True)
class ApprovalChoice:
    label: str
    answer: Answer
    #: The answer most people give, drawn as the one to press.
    suggested: bool = False
    tooltip: str = ""


CHOICES = (
    ApprovalChoice("Allow once", Answer.ONCE, suggested=True),
    ApprovalChoice(
        "Always allow here",
        Answer.ALWAYS,
        tooltip=(
            "Allow this and anything like it in this Project, from now "
            "on, until you remove it from your rules"
        ),
    ),
    ApprovalChoice("Deny", Answer.DENY),
)


@dataclass(frozen=True)
class ApprovalView:
    question: str
    shown: Detail
    choices: tuple[ApprovalChoice, ...]


def approval_view(held: Step) -> ApprovalView:
    return ApprovalView(held.question, detail(held), CHOICES)


def typed_reply(text: str) -> tuple[Answer, str] | None:
    """Nothing typed is no answer."""
    reply = text.strip()
    return (Answer.DENY, reply) if reply else None
