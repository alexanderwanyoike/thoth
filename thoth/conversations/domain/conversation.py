"""The conversation as the bar shows it, kept apart from GTK so it is tested."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from thoth.activity import THINKING, WRITING, Step
from thoth.conversations.domain.answer_state import State
from thoth.conversations.domain.turn import Turn
from thoth.conversations.domain.waiting import Waiting
from thoth.detail import patched_file
from thoth.engine import (
    Action,
    ActionFields,
    Answered,
    Attachment,
    Delivered,
    Event,
    Failed,
    Finished,
    FormAsked,
    ModelRef,
    PastTurn,
    Stopped,
    Text,
    ToolCalled,
    ToolFinished,
)
from thoth.log import Change
from thoth.markdown import next_step
from thoth.permissions import (
    EXPIRED_REASON,
    AdminRequest,
    Allowed,
    Asking,
    Decision,
    Refused,
)
from thoth.proposals import Proposal
from thoth.status import Status
from thoth.titles import title_of


def _subject(fields: ActionFields) -> str:
    """What a tool works on, as a step names it."""
    named = (
        fields.command
        or fields.path
        or fields.pattern
        or fields.url
        or fields.query
        or fields.agent
    )
    return named or patched_file(fields.patch) or ""


def _ran(name: str, event: ToolCalled) -> Step:
    """A tool the Engine ran without asking, as the step it would have been."""
    subject = _subject(event.fields)
    resources = (subject,) if subject else ()
    return _step_of(name, resources, True, event.call, event)


def _step_of(
    action: str,
    resources: tuple[str, ...],
    allowed: bool,
    call: str,
    called: ToolCalled | Step | None,
) -> Step:
    """A step with the input and fields from its tool call or approval card."""
    if called is None:
        return Step(action, resources, allowed, call)
    return Step(action, resources, allowed, call, called.input, fields=called.fields)


def _previous_approval(turn: Turn, call: str) -> Step | None:
    if turn.held is not None and turn.held.call == call:
        return turn.held
    for _, step in turn.queued:
        if step.call == call:
            return step
    return next(
        (step for step in turn.steps if step.call == call and step.allowed), None
    )


class Conversation:
    def __init__(
        self, *, session: str | None = None, folder: Path | None = None
    ) -> None:
        self.session = session
        self.folder = folder
        self.turns: list[Turn] = []
        #: The model the next answer uses: the last that answered, or one chosen
        #: since, which the rest of an answer running when it was chosen does
        #: not undo.
        self.model: ModelRef | None = None
        #: The answer running when a model was chosen: its later steps may
        #: still name the model before it.
        self._chosen_during: Turn | None = None
        self.tokens_spent = 0
        #: Each step's text is written on its own, so the next starts a paragraph.
        self.step_ended = False
        #: Pending calls until a card or decision takes them or the tool finishes.
        self.calls: dict[str, ToolCalled] = {}
        #: Messages sent while busy, in order, until each reaches the model.
        self.waiting: list[Waiting] = []

    @property
    def begun(self) -> bool:
        """A first message was asked, even one the Engine refused."""
        return self.session is not None or bool(self.turns)

    @property
    def title(self) -> str | None:
        return title_of(self.turns[0].question) if self.turns else None

    @property
    def programs(self) -> list[str]:
        """Every Program this Conversation has changed, in the order it first did."""
        return list(
            dict.fromkeys(name for turn in self.turns for name in turn.programs)
        )

    @property
    def busy(self) -> bool:
        return bool(self.turns) and self.turns[-1].state in (
            State.WAITING,
            State.ANSWERING,
        )

    @property
    def waits_for_person(self) -> bool:
        """A card is open on its latest answer."""
        return bool(self.turns) and self.turns[-1].waits_for_person

    def model_in_play(self, default: ModelRef | None) -> ModelRef | None:
        """Its model, else ``default``."""
        return self.model or default

    def chose(self, model: ModelRef) -> None:
        """``model`` answers next: the Engine switched the session to it."""
        self.model = model
        self._chosen_during = self.turns[-1] if self.busy else None

    def can_go_back(self, turn: Turn) -> bool:
        """Whether going back to before ``turn`` can be offered: it was sent,
        and nothing is answering, which the Engine would refuse."""
        return bool(turn.message) and not self.busy

    def can_try_again(self, turn: Turn) -> bool:
        """Only the latest: trying an earlier one again would drop every
        answer after it unasked."""
        return self.can_go_back(turn) and turn is self.turns[-1]

    def asked(self, question: str, attachments: tuple[Attachment, ...] = ()) -> Turn:
        turn = Turn(question, attachments=attachments)
        if self.turns:
            self.turns[-1].keep_child_cards(turn)
        self.turns.append(turn)
        return turn

    @classmethod
    def restored(
        cls,
        past: list[PastTurn],
        tokens_spent: int = 0,
        changes: list[list[Change]] | None = None,
        proposals: list[list[Proposal]] | None = None,
        attachments: dict[str, tuple[Attachment, ...]] | None = None,
    ) -> Conversation:
        """A past Conversation as it ended, with what each answer changed.

        ``changes`` and ``proposals`` hold one list per question the log saw,
        matched to the latest answers: answers from before the log began have
        none. ``attachments`` holds what each message was sent with."""
        sent_with = attachments or {}
        talk = cls()
        talk.tokens_spent = tokens_spent
        for turn in past:
            talk.turns.append(
                Turn(
                    turn.question,
                    turn.answer,
                    State.DONE,
                    turn.model,
                    message=turn.message,
                    finished=turn.finished,
                    attachments=sent_with.get(turn.message, ()),
                )
            )
            talk.model = turn.model or talk.model
        talk.restore_records(changes or [], proposals or [])
        return talk

    def restore_records(
        self, changes: list[list[Change]], proposals: list[list[Proposal]]
    ) -> None:
        for answer, made in zip(reversed(self.turns), reversed(changes), strict=False):
            answer.changes = made
        for answer, proposed in zip(
            reversed(self.turns), reversed(proposals), strict=False
        ):
            answer.proposals = proposed

    def queued(self, message: str, text: str) -> None:
        self.waiting.append(Waiting(message, text))

    def unqueued(self, message: str) -> str:
        """Take a waiting message back; its text, or nothing if it has gone."""
        for waiting in self.waiting:
            if waiting.message == message:
                self.waiting.remove(waiting)
                return waiting.text
        return ""

    def _delivered(self, message: str) -> None:
        """A waiting message the model took in starts the next question; the
        answer it steered goes on under it."""
        text = self.unqueued(message)
        if not text:
            return
        steered = self.turns[-1] if self.busy else None
        if steered is not None:
            steered.end(State.DONE)
        self.asked(text)
        if steered is not None and steered is self._chosen_during:
            self._chosen_during = self.turns[-1]

    def needs_password(self, request: AdminRequest) -> None:
        if self.turns:
            self.turns[-1].admin = request

    def password_answered(self) -> None:
        for turn in self.turns:
            turn.admin = None

    def password_expired(self) -> None:
        for turn in self.turns:
            if turn.admin is not None:
                turn.admin = None
                turn.note = EXPIRED_REASON

    def form_answered(self) -> None:
        if self.turns:
            self.turns[-1].form = None
            self.turns[-1].doing = THINKING
            self.turns[-1].note = ""

    def form_submitted(self, form_id: str) -> None:
        if not self.turns:
            return
        turn = self.turns[-1]
        if turn.form is not None and turn.form.form == form_id:
            turn.submitting_form = form_id
            self.form_answered()

    def form_resolved(self, form: FormAsked, why: str | None) -> None:
        if not self.turns:
            return
        turn = self.turns[-1]
        if turn.submitting_form == form.form:
            turn.submitting_form = None
            if why is not None:
                self.form_refused(form, why)
        elif why is None and turn.form == form:
            self.form_answered()

    def form_refused(self, form: FormAsked, why: str) -> None:
        if self.busy:
            self.apply(form)
            self.turns[-1].note = f"Your answer was not sent: {why}"

    def changed(self, changes: list[Change]) -> None:
        """Record what the latest question led to, as the Harness log has it."""
        if self.turns:
            self.turns[-1].changes = changes

    def ran(self, tools: list[str]) -> None:
        """The tools of Osiris's own servers run so far for the latest
        question, as they logged them; each becomes a step once."""
        if not self.turns:
            return
        turn = self.turns[-1]
        for tool in tools[turn.served :]:
            turn.steps.append(Step(tool, (), True))
            turn.doing = turn.steps[-1].doing
        turn.served = max(turn.served, len(tools))

    def proposed(self, proposals: list[Proposal]) -> None:
        """Record the skills the latest answer proposed, as the log has them."""
        if self.turns:
            self.turns[-1].proposals = proposals

    def _call(self, call: str) -> ToolCalled | None:
        return self.calls.pop(call, None) if call else None

    def _called(self, turn: Turn, event: ToolCalled) -> None:
        """A tool call: the task list, or a step the Engine ran without asking."""
        call, name = event.call, event.name
        if name == Action.TASKS:
            turn.tasks = list(event.fields.tasks)
            return
        self.calls[call] = event
        # The catalogue's code is no step: the tool servers report what they ran.
        if name and name != "execute":
            turn.steps.append(_ran(name, event))
            turn.doing = turn.steps[-1].doing

    def _step(
        self,
        turn: Turn,
        event: Asking | ToolCalled | Allowed | Refused | ToolFinished,
    ) -> None:
        match event:
            case Asking():
                self._asking(turn, event)
            case ToolFinished(_, call, output, error, exit_status, _, shown):
                self.calls.pop(call, None)
                turn.steps = [
                    replace(
                        step,
                        output=output,
                        error=error,
                        exit=exit_status,
                        pictures=shown,
                    )
                    if step.call == call
                    else step
                    for step in turn.steps
                ]
                if not any(step.call == call for step in turn.steps):
                    turn.shown += shown
            case ToolCalled():
                self._called(turn, event)
            case Allowed(_, action, resources, call):
                held = turn.take_approval(call)
                if not any(step.call == call for step in turn.steps if call):
                    details = held or self._call(call)
                    turn.steps.append(_step_of(action, resources, True, call, details))
                turn.doing = turn.steps[-1].doing
            case Refused(_, action, resources, call, reason):
                details = turn.take_approval(call) or self._call(call)
                turn.steps.append(
                    replace(
                        _step_of(action, resources, False, call, details),
                        refused_by=reason,
                    )
                )
                turn.doing = THINKING

    def _asking(self, turn: Turn, event: Asking) -> None:
        """A request for permission: shown now, or queued behind the one on
        screen, and never twice."""
        turn.doing = Status.WAITING.value
        if any(card.request == event.request for card in turn.pending_approvals()):
            return
        call = event.call
        called: ToolCalled | Step | None = self.calls.pop(call, None)
        if call:
            called = called or _previous_approval(turn, call)
            turn.steps = [step for step in turn.steps if step.call != call]
        held = _step_of(event.action, event.resources, True, call, called)
        if turn.asking is None:
            turn.asking, turn.held = event, held
        else:
            turn.queued.append((event, held))

    def _streamed(self, turn: Turn, delta: str) -> None:
        if self.step_ended:
            turn.answer = next_step(turn.answer)
        self.step_ended = False
        turn.answer += delta
        if turn.state is not State.ANSWERING:
            turn.move(State.ANSWERING)
        turn.doing = WRITING

    def _ended(self, turn: Turn, event: Finished | Stopped | Failed) -> None:
        match event:
            case Finished():
                turn.end(State.DONE)
            case Stopped():
                turn.end(State.STOPPED)
            case Failed(_, message):
                turn.end(State.FAILED)
                turn.error = message

    def apply(self, event: Event | Decision) -> None:
        if not self.turns:
            return
        turn = self.turns[-1]
        match event:
            case Text(_, delta):
                self._streamed(turn, delta)
            case Answered(_, model, tokens, _):
                turn.model = model
                if turn is not self._chosen_during or model == self.model:
                    self.model = model
                    self._chosen_during = None
                turn.doing = THINKING
                self.step_ended = True
                self.tokens_spent += tokens.input + tokens.output + tokens.reasoning
            case Asking() | ToolCalled() | Allowed() | Refused() | ToolFinished():
                self._step(turn, event)
            case FormAsked():
                if turn.submitting_form != event.form:
                    turn.submitting_form = None
                    turn.form = event
                    turn.doing = Status.WAITING.value
            case Delivered(_, message):
                self._delivered(message)
            case Finished() | Stopped() | Failed():
                self._ended(turn, event)
