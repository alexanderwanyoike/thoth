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
    OPENCODE,
    Abilities,
    ActionFields,
    Answered,
    Delivered,
    Event,
    Failed,
    Finished,
    FormAsked,
    ModelRef,
    PastTurn,
    PlanUsed,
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
from thoth.tasks import TASK_TOOL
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
    called: ToolCalled | None,
) -> Step:
    """A step, with what its tool call gave it when the call was seen."""
    if called is None:
        return Step(action, resources, allowed, call)
    return Step(action, resources, allowed, call, called.input, fields=called.fields)


class Conversation:
    def __init__(
        self, *, session: str | None = None, folder: Path | None = None
    ) -> None:
        self.session = session
        self.folder = folder
        self.turns: list[Turn] = []
        self.model: ModelRef | None = None
        self.engine = OPENCODE
        self.tokens_spent = 0
        #: The latest use of each of the person's plan limits, by its name.
        self.plan: dict[str, PlanUsed] = {}
        #: Each step's text is written on its own, so the next starts a paragraph.
        self.step_ended = False
        #: Each tool call, kept until a decision names it.
        self.calls: dict[str, ToolCalled] = {}
        #: Messages sent while busy, in order, until each reaches the model.
        self.waiting: list[Waiting] = []
        #: Messages the Engine took in before the window heard they were
        #: queued: each starts its question as soon as it is.
        self._taken_early: set[str] = set()
        #: What its Engine can do, set when Thoth keeps it.
        self.abilities = Abilities()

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

    def model_label(self, default: ModelRef | None) -> str:
        """The model in play: the last that answered, else the one chosen."""
        model = self.model or default
        return f"{model.provider} / {model.model}" if model else "default model"

    @property
    def model_can_change(self) -> bool:
        """Not while a draft's first question is on its way: it went with a
        model already, and there is no Conversation yet to switch."""
        return self.session is not None or not self.busy

    def to_take_back(self) -> list[Waiting]:
        """What Stop puts back in the composer: nothing when the Engine
        cannot take a waiting message back."""
        return list(self.waiting) if self.abilities.take_back else []

    def can_go_back(self, turn: Turn) -> bool:
        """Whether going back to before ``turn`` can be offered: its Engine
        can, it was sent, and nothing is answering, which the Engine would
        refuse."""
        return self.abilities.go_back and bool(turn.message) and not self.busy

    def can_try_again(self, turn: Turn) -> bool:
        """Only the latest: trying an earlier one again would drop every
        answer after it unasked."""
        return self.can_go_back(turn) and turn is self.turns[-1]

    def asked(self, question: str) -> Turn:
        turn = Turn(question)
        self.turns.append(turn)
        return turn

    @classmethod
    def restored(
        cls,
        past: list[PastTurn],
        tokens_spent: int = 0,
        changes: list[list[Change]] | None = None,
        proposals: list[list[Proposal]] | None = None,
    ) -> Conversation:
        """A past Conversation as it ended, with what each answer changed.

        ``changes`` and ``proposals`` hold one list per question the log saw,
        matched to the latest answers: answers from before the log began have
        none."""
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
        if message in self._taken_early:
            self._taken_early.discard(message)
            self._starts(text)
            return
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
            self._taken_early.add(message)
            return
        self._starts(text)

    def _starts(self, text: str) -> None:
        if self.busy:
            self.turns[-1].end(State.DONE)
        self.asked(text)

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
        if name == TASK_TOOL:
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
        if isinstance(event, Allowed | Refused) and (
            turn.asking is None or turn.asking.call == event.call
        ):
            turn.asking, turn.held = turn.queued.pop(0) if turn.queued else (None, None)
        match event:
            case Asking():
                self._asking(turn, event)
            case ToolFinished(_, call, output, error, exit_status):
                turn.steps = [
                    replace(step, output=output, error=error, exit=exit_status)
                    if step.call == call
                    else step
                    for step in turn.steps
                ]
            case ToolCalled():
                self._called(turn, event)
            case Allowed(_, action, resources, call):
                if not any(step.call == call for step in turn.steps if call):
                    turn.steps.append(
                        _step_of(action, resources, True, call, self._call(call))
                    )
                turn.doing = turn.steps[-1].doing
            case Refused(_, action, resources, call, reason):
                turn.steps.append(
                    replace(
                        _step_of(action, resources, False, call, self._call(call)),
                        refused_by=reason,
                    )
                )
                turn.doing = THINKING

    def _asking(self, turn: Turn, event: Asking) -> None:
        """A request for permission: shown now, or queued behind the one on
        screen, and never twice."""
        turn.steps = [step for step in turn.steps if step.call != event.call]
        turn.doing = Status.WAITING.value
        called = self.calls.get(event.call)
        held = _step_of(event.action, event.resources, True, event.call, called)
        waiting = [turn.asking, *(asked for asked, _ in turn.queued)]
        if any(w is not None and w.request == event.request for w in waiting):
            return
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
            case PlanUsed():
                self.plan[event.window] = event
            case Answered(_, model, tokens, _):
                turn.model = self.model = model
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
