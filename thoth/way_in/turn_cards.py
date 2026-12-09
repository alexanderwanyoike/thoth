from typing import Literal

from thoth.conversations import Turn
from thoth.way_in.admin import AdminForm, decode_admin, encode_admin
from thoth.way_in.approval import ApprovalForm, decode_approval, encode_approval
from thoth.way_in.form import CardForm, decode_form, encode_form
from thoth.way_in.queued_approval import QueuedApprovalForm
from thoth.way_in.step import decode_step, encode_step
from thoth.way_in.typed_form import TypedForm


class TurnCardsForm(TypedForm[Literal["turn_cards"]]):
    admin: AdminForm | None
    approval: ApprovalForm | None
    form: CardForm | None
    submitting_form: str | None
    queued: list[QueuedApprovalForm]


def encode_turn_cards(turn: Turn) -> TurnCardsForm:
    return {
        "type": "turn_cards",
        "admin": encode_admin(turn.admin) if turn.admin is not None else None,
        "approval": encode_approval(turn.asking) if turn.asking is not None else None,
        "form": encode_form(turn.form) if turn.form is not None else None,
        "submitting_form": turn.submitting_form,
        "queued": [
            {
                "type": "queued_approval",
                "approval": encode_approval(approval),
                "step": encode_step(step),
            }
            for approval, step in turn.queued
        ],
    }


def restore_turn_cards(turn: Turn, cards: TurnCardsForm) -> None:
    turn.admin = decode_admin(cards["admin"]) if cards["admin"] is not None else None
    turn.asking = (
        decode_approval(cards["approval"]) if cards["approval"] is not None else None
    )
    turn.form = decode_form(cards["form"]) if cards["form"] is not None else None
    turn.submitting_form = cards["submitting_form"]
    turn.queued = [
        (decode_approval(card["approval"]), decode_step(card["step"]))
        for card in cards["queued"]
    ]
