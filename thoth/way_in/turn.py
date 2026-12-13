from typing import Literal, NotRequired

from thoth.conversations import State, Turn
from thoth.way_in.attachment import (
    AttachmentForm,
    attachments_in,
    encode_attachment,
)
from thoth.way_in.model import ModelForm, decode_model, encode_model
from thoth.way_in.proposal import ProposalForm, decode_proposal, encode_proposal
from thoth.way_in.recorded_change import (
    RecordedChangeForm,
    decode_recorded_change,
    encode_recorded_change,
)
from thoth.way_in.step import StepForm, decode_step, encode_step
from thoth.way_in.task import TaskForm, decode_task, encode_task
from thoth.way_in.turn_cards import TurnCardsForm, encode_turn_cards, restore_turn_cards
from thoth.way_in.typed_form import TypedForm


class TurnForm(TypedForm[Literal["turn"]]):
    question: str
    answer: str
    state: str
    model: ModelForm | None
    steps: list[StepForm]
    doing: str
    error: str
    changes: list[RecordedChangeForm]
    served: int
    proposals: list[ProposalForm]
    held: StepForm | None
    cards: TurnCardsForm
    tasks: list[TaskForm]
    message: str
    note: str
    finished: float | None
    attachments: list[AttachmentForm]
    #: Left out by a service from before connectors' pictures were shown.
    shown: NotRequired[list[AttachmentForm]]


def encode_turn(turn: Turn) -> TurnForm:
    return {
        "type": "turn",
        "question": turn.question,
        "answer": turn.answer,
        "state": turn.state.value,
        "model": encode_model(turn.model) if turn.model is not None else None,
        "steps": [encode_step(step) for step in turn.steps],
        "doing": turn.doing,
        "error": turn.error,
        "changes": [encode_recorded_change(change) for change in turn.changes],
        "served": turn.served,
        "proposals": [encode_proposal(proposal) for proposal in turn.proposals],
        "held": encode_step(turn.held) if turn.held is not None else None,
        "cards": encode_turn_cards(turn),
        "tasks": [encode_task(task) for task in turn.tasks],
        "message": turn.message,
        "note": turn.note,
        "finished": turn.finished,
        "attachments": [encode_attachment(each) for each in turn.attachments],
        "shown": [encode_attachment(each) for each in turn.shown],
    }


def decode_turn(form: TurnForm) -> Turn:
    turn = Turn(
        question=form["question"],
        answer=form["answer"],
        state=State(form["state"]),
        model=decode_model(form["model"]) if form["model"] is not None else None,
        steps=[decode_step(step) for step in form["steps"]],
        doing=form["doing"],
        error=form["error"],
        changes=[decode_recorded_change(change) for change in form["changes"]],
        served=form["served"],
        proposals=[decode_proposal(proposal) for proposal in form["proposals"]],
        held=decode_step(form["held"]) if form["held"] is not None else None,
        tasks=[decode_task(task) for task in form["tasks"]],
        message=form["message"],
        note=form["note"],
        finished=form["finished"],
        attachments=attachments_in(form["attachments"]),
        shown=attachments_in(form.get("shown", [])),
    )
    restore_turn_cards(turn, form["cards"])
    return turn
