"""One question of a Conversation and its answer."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

from thoth.activity import THINKING, Step
from thoth.conversations.domain.answer_state import MOVES, State
from thoth.conversations.domain.move_not_allowed import MoveNotAllowed
from thoth.engine import (
    Attachment,
    FormAsked,
    ModelRef,
    Task,
)
from thoth.log import Change
from thoth.permissions import AdminRequest, Asking
from thoth.proposals import Proposal


@dataclass
class Turn:
    question: str
    answer: str = ""
    state: State = State.WAITING
    model: ModelRef | None = None
    steps: list[Step] = field(default_factory=list)
    #: What Osiris is doing now, in words.
    doing: str = THINKING
    error: str = ""
    changes: list[Change] = field(default_factory=list)
    #: The runs Osiris's own tool servers logged, already shown as steps.
    served: int = 0
    #: Skills proposed while answering, for the person to keep or not.
    proposals: list[Proposal] = field(default_factory=list)
    #: A command of this answer's waiting for the administrator password.
    admin: AdminRequest | None = None
    #: An action of this answer's waiting for the person to answer its card,
    #: and the step it would be, with the input the model gave it.
    asking: Asking | None = None
    held: Step | None = None
    #: Actions asked about while a card was already open, each with its step,
    #: shown in turn as the one before is answered.
    queued: list[tuple[Asking, Step]] = field(default_factory=list)
    #: What the model asked the person, waiting for their answer.
    form: FormAsked | None = None
    submitting_form: str | None = None
    #: The Engine's plan for this answer, as it last reported it.
    tasks: list[Task] = field(default_factory=list)
    #: The question's message at the Engine, once it has been sent.
    message: str = ""
    #: A word from Thoth about this question, such as why it could not go back.
    note: str = ""
    #: When the answer ended or, past and unanswered, when it was asked, in
    #: seconds since the epoch; None while it runs.
    finished: float | None = None
    #: The pictures and videos the question was sent with.
    attachments: tuple[Attachment, ...] = ()
    #: The pictures a call with no step gave back, such as a connector's.
    shown: tuple[Attachment, ...] = ()

    @property
    def commits(self) -> list[tuple[str, str]]:
        """Each Program commit the question made, as (Program, commit)."""
        return [
            (change.undo["name"], change.undo["commit"])
            for change in self.changes
            if change.undo and change.undo.get("action") == "revert_commit"
        ]

    @property
    def programs(self) -> list[str]:
        """The Programs this turn changed, each once, in the order they changed."""
        named = (change.program for change in self.changes if change.program)
        return list(dict.fromkeys(named))

    def __setattr__(self, name: str, value: object) -> None:
        if name == "state" and "state" in self.__dict__:
            raise AttributeError("An answer's state moves only through move")
        super().__setattr__(name, value)

    def move(self, to: State) -> None:
        if to not in MOVES[self.state]:
            raise MoveNotAllowed(
                f"An answer cannot go from {self.state.value} to {to.value}"
            )
        object.__setattr__(self, "state", to)

    @property
    def waits_for_person(self) -> bool:
        """An approval, form or admin password card is open on it."""
        return any(
            card is not None for card in (self.asking, self.held, self.form, self.admin)
        )

    def pending_approvals(self) -> Iterator[Asking]:
        if self.asking is not None:
            yield self.asking
        for asking, _ in self.queued:
            yield asking

    def take_approval(self, call: str) -> Step | None:
        if self.asking is not None and self.asking.call == call:
            held = self.held
            self.asking, self.held = self.queued.pop(0) if self.queued else (None, None)
            return held
        for index, (asking, step) in enumerate(self.queued):
            if asking.call == call:
                del self.queued[index]
                return step
        return None

    def not_sent(self, error: str) -> None:
        """The Engine refused the question, maybe after it took it and
        began (the send timed out), so a card it opened stays for the
        person to answer."""
        self.move(State.FAILED)
        if self.finished is None:
            self.finished = time.time()
        self.error = error

    def keep_child_cards(self, target: Turn) -> None:
        """Background children can still be waiting after the parent replies."""
        cards = self.queued
        if self.asking is not None and self.held is not None:
            cards = [(self.asking, self.held), *cards]
        self.asking = self.held = None
        self.queued = []
        pending = [(card, step) for card, step in cards if card.child]
        if pending:
            target.asking, target.held = pending[0]
            target.queued = pending[1:]

    def end(self, state: State, clock: Callable[[], float] = time.time) -> None:
        self.move(state)
        self.finished = clock()
        self.keep_child_cards(self)
        self.form = None
        self.submitting_form = None
