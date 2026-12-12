"""What the approval card shows and what an answer on it means, decided
without GTK."""

from __future__ import annotations

from thoth.activity import Step
from thoth.detail import detail
from thoth.engine import Action
from thoth.permissions import Answer
from thoth.ui.approval_presenter import ApprovalChoice, approval_view, typed_reply

HELD = Step(
    Action.COMMAND, ("ls /etc",), call="call_1", input={"command": "ls -la /etc"}
)


def test_the_card_shows_the_exact_action_and_three_answers() -> None:
    view = approval_view(HELD)

    assert (view.question, view.shown) == (HELD.question, detail(HELD))
    assert view.choices == (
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


def test_the_card_leaves_out_always_allow_when_the_engine_does_not_take_it() -> None:
    answers = [choice.answer for choice in approval_view(HELD, always=False).choices]
    assert answers == [Answer.ONCE, Answer.DENY]


def test_what_the_person_types_refuses_the_action_and_says_what_to_do() -> None:
    assert typed_reply("  use ls instead  ") == (Answer.DENY, "use ls instead")
    assert typed_reply("   ") is None
