from pathlib import Path
from typing import Literal

from thoth.conversations import Conversation, Waiting
from thoth.way_in.abilities_form import (
    AbilitiesForm,
    decode_abilities,
    encode_abilities,
)
from thoth.way_in.model import ModelForm, decode_model, encode_model
from thoth.way_in.plan_used_form import (
    PlanUsedForm,
    decode_plan_used,
    encode_plan_used,
)
from thoth.way_in.tool_called_form import (
    ToolCalledForm,
    decode_tool_called,
    encode_tool_called,
)
from thoth.way_in.turn import TurnForm, decode_turn, encode_turn
from thoth.way_in.typed_form import TypedForm
from thoth.way_in.waiting import WaitingForm


class ConversationForm(TypedForm[Literal["conversation"]]):
    sequence: int
    session: str | None
    folder: str | None
    turns: list[TurnForm]
    model: ModelForm | None
    engine: str
    tokens_spent: int
    plan: list[PlanUsedForm]
    waiting: list[WaitingForm]
    step_ended: bool
    calls: dict[str, ToolCalledForm]
    abilities: AbilitiesForm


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
        "engine": conversation.engine,
        "tokens_spent": conversation.tokens_spent,
        "plan": [encode_plan_used(used) for used in conversation.plan.values()],
        "waiting": [
            {"type": "waiting", "message": item.message, "text": item.text}
            for item in conversation.waiting
        ],
        "step_ended": conversation.step_ended,
        "calls": {
            call: encode_tool_called(called)
            for call, called in conversation.calls.items()
        },
        "abilities": encode_abilities(conversation.abilities),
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
    conversation.engine = form["engine"]
    conversation.tokens_spent = form["tokens_spent"]
    conversation.plan = {
        used.window: used for used in map(decode_plan_used, form["plan"])
    }
    conversation.waiting = [
        Waiting(item["message"], item["text"]) for item in form["waiting"]
    ]
    conversation.step_ended = form["step_ended"]
    conversation.calls = {
        call: decode_tool_called(called) for call, called in form["calls"].items()
    }
    conversation.abilities = decode_abilities(form["abilities"])
    return conversation, form["sequence"]
