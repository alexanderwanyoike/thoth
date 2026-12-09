from pathlib import Path
from typing import Literal

from thoth.conversations import Conversation, Waiting
from thoth.way_in.model import ModelForm, decode_model, encode_model
from thoth.way_in.turn import TurnForm, decode_turn, encode_turn
from thoth.way_in.typed_form import TypedForm
from thoth.way_in.waiting import WaitingForm


class ConversationForm(TypedForm[Literal["conversation"]]):
    sequence: int
    session: str | None
    folder: str | None
    turns: list[TurnForm]
    model: ModelForm | None
    tokens_spent: int
    waiting: list[WaitingForm]
    step_ended: bool
    inputs: dict[str, dict[str, object]]


def encode_conversation(conversation: Conversation, sequence: int) -> ConversationForm:
    return {
        "type": "conversation",
        "sequence": sequence,
        "session": conversation.session,
        "folder": str(conversation.folder) if conversation.folder is not None else None,
        "turns": [encode_turn(turn) for turn in conversation.turns],
        "model": encode_model(conversation.model)
        if conversation.model is not None
        else None,
        "tokens_spent": conversation.tokens_spent,
        "waiting": [
            {"type": "waiting", "message": item.message, "text": item.text}
            for item in conversation.waiting
        ],
        "step_ended": conversation.step_ended,
        "inputs": {call: dict(given) for call, given in conversation.inputs.items()},
    }


def decode_conversation(form: ConversationForm) -> tuple[Conversation, int]:
    conversation = Conversation(
        session=form["session"],
        folder=Path(form["folder"]) if form["folder"] is not None else None,
    )
    conversation.turns = [decode_turn(turn) for turn in form["turns"]]
    conversation.model = (
        decode_model(form["model"]) if form["model"] is not None else None
    )
    conversation.tokens_spent = form["tokens_spent"]
    conversation.waiting = [
        Waiting(item["message"], item["text"]) for item in form["waiting"]
    ]
    conversation.step_ended = form["step_ended"]
    conversation.inputs = dict(form["inputs"])
    return conversation, form["sequence"]
