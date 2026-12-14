"""The engine module owns the Engine port and its events, models, the Engine
router and the Engine adapters. Its public API today is everything this file
defines; it splits into layers when the Engine card moves its code.

The Engine port is what the Harness rents for model access and the agent loop.

The shape follows what opencode exposes (ADR 0015): sessions, prompts, a
stream of events, tool requests the client answers, and an interrupt. Another
Engine has to fit it.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterator, Mapping
from dataclasses import dataclass, field, replace
from enum import Enum
from pathlib import Path
from typing import Protocol, runtime_checkable

from thoth.engine.domain import (
    Action as Action,
    ActionFields as ActionFields,
    Attachment as Attachment,
    AttachmentRefused as AttachmentRefused,
    EngineBusy as EngineBusy,
    EngineError as EngineError,
    EngineNotFound as EngineNotFound,
    Progress as Progress,
    Task as Task,
)
from thoth.picker import Reference


class Reply(Enum):
    """How a ``ToolRequested`` is answered."""

    ONCE = "once"
    #: Allowed, and the Engine keeps allowing what it suggests, in the Project.
    ALWAYS = "always"
    REJECT = "reject"


@dataclass(frozen=True)
class ModelRef:
    provider: str
    model: str
    #: The effort level, as the Engine names it; None is the model's default.
    variant: str | None = None

    def at(self, variant: str | None) -> ModelRef:
        """The same model at another effort level."""
        return replace(self, variant=variant)

    def within(self, levels: Collection[str]) -> ModelRef:
        """The same model, its level kept only where ``levels``, the levels
        the model lists, has it; else at its default."""
        return self if self.variant in levels else self.at(None)


@dataclass(frozen=True)
class Tokens:
    input: int
    output: int
    reasoning: int
    cache_read: int
    cache_write: int


@dataclass(frozen=True)
class Text:
    """A piece of the answer, as it streams."""

    session: str
    delta: str


@dataclass(frozen=True)
class ToolCalled:
    """The model called a tool, whether or not it was allowed to run."""

    session: str
    call: str
    input: dict[str, object]
    executed: bool
    #: The tool as the Engine names it, which may differ from its action.
    name: str = ""
    #: What it works on, filled by the Engine's adapter from ``input``.
    fields: ActionFields = field(default_factory=ActionFields)


@dataclass(frozen=True)
class ToolRequested:
    """A tool waits for the Harness to allow or reject it."""

    session: str
    request: str
    action: str
    resources: tuple[str, ...]
    #: The ``ToolCalled`` it asks for; empty when the Engine does not say.
    call: str = ""
    #: Patterns the Engine suggests for allowing it again without asking.
    patterns: tuple[str, ...] = ()
    #: A child owns the reply even though its Conversation owns the card.
    reply_session: str | None = None

    def for_conversation(self, session: str) -> ToolRequested:
        if session == self.session:
            return self
        return replace(
            self, session=session, reply_session=self.reply_session or self.session
        )


@dataclass(frozen=True)
class ToolPicture:
    """A picture a tool gave back, such as one the model read."""

    mime: str
    name: str
    data: bytes


@dataclass(frozen=True)
class ToolFinished:
    """A tool has run: what it gave back, or why it failed."""

    session: str
    call: str
    output: str
    error: str = ""
    #: A command's exit status, when the tool ran one.
    exit: int | None = None
    #: As the Engine gave them; the service keeps them as files.
    pictures: tuple[ToolPicture, ...] = ()
    #: Those pictures, as the files the service kept.
    shown: tuple[Attachment, ...] = ()


@dataclass(frozen=True)
class Choice:
    """One answer a form field offers."""

    #: What the reply carries when it is chosen.
    value: str
    label: str
    description: str = ""


@dataclass(frozen=True)
class FormField:
    """One thing a form asks: chosen from its choices or, if it allows, typed."""

    key: str
    title: str
    text: str
    choices: tuple[Choice, ...] = ()
    #: Several choices may be picked at once.
    multiple: bool = False
    #: An answer of the person's own may be typed instead.
    custom: bool = False


#: A question's answer: a value, or several where several may be picked.
FormAnswer = str | tuple[str, ...]


@dataclass(frozen=True)
class FormAsked:
    """The model asks the person something and waits until the form is answered."""

    session: str
    form: str
    fields: tuple[FormField, ...]


@dataclass(frozen=True)
class Delivered:
    """A message that waited while the model worked has reached it."""

    session: str
    message: str


@dataclass(frozen=True)
class Answered:
    """One step of the answer is complete, and this model gave it."""

    session: str
    model: ModelRef
    tokens: Tokens
    cost: float


@dataclass(frozen=True)
class Finished:
    session: str


@dataclass(frozen=True)
class Stopped:
    session: str


@dataclass(frozen=True)
class Failed:
    session: str
    message: str


Event = (
    Text
    | ToolCalled
    | ToolRequested
    | ToolFinished
    | FormAsked
    | Delivered
    | Answered
    | Finished
    | Stopped
    | Failed
)


@dataclass(frozen=True)
class Past:
    """A Conversation the Harness had, as the Engine keeps it."""

    session: str
    title: str
    directory: Path
    #: Seconds since the epoch.
    updated: float
    model: ModelRef | None = None


@dataclass(frozen=True)
class Question:
    """What the person sends: the text, what they picked in it and the images
    and videos they attached."""

    text: str
    references: tuple[Reference, ...] = ()
    attachments: tuple[Attachment, ...] = ()
    #: Thoth's own lines for the model, after the person's words: what it
    #: sent in place of an attachment, say.
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class PastTurn:
    question: str
    answer: str
    model: ModelRef | None
    #: The question's message at the Engine.
    message: str = ""
    #: When the answer's last step ended or, with no answer, when it was
    #: asked, in seconds since the epoch.
    finished: float | None = None


@dataclass(frozen=True)
class FileChange:
    """A file a revert puts back: what happens to it, and the diff."""

    path: str
    status: str
    additions: int
    deletions: int
    patch: str


@dataclass(frozen=True)
class Revert:
    """A revert staged by the Engine: the files it put back, and whether it
    could put files back at all (outside a git repository it cannot)."""

    files: tuple[FileChange, ...]
    restorable: bool


@runtime_checkable
class Engine(Protocol):
    def start(
        self, model: ModelRef | None = None, directory: Path | None = None
    ) -> str:
        """Open a session and return its id; None leaves the Engine's default
        model, or its own folder."""
        ...

    def send(self, session: str, question: Question) -> str:
        """Send a message, with the files and skills picked in it; while the
        session is busy it waits and steers the model at its next step.
        Answers where it waits."""
        ...

    def withdraw(self, session: str, message: str) -> None:
        """Take back a message that is still waiting."""
        ...

    def refusal(
        self,
        attachments: tuple[Attachment, ...],
        session: str | None,
        model: ModelRef | None,
        folder: Path,
    ) -> str | None:
        """Why this Engine will not take a question's attachments to the
        Conversation ``session``, for the person; None when it takes them. A
        new Conversation, ``session`` None, opens on ``model`` in ``folder``;
        one that exists keeps its own model."""
        ...

    def as_stills(self, attachment: Attachment) -> bool:
        """Whether this Engine takes ``attachment`` only as stills: a video
        for an Engine that gives the model no video."""
        ...

    def events(self, on_ready: Callable[[], None] | None = None) -> Iterator[Event]:
        """Every session's events, for as long as the Engine runs."""
        ...

    def reply(self, session: str, request: str, answer: Reply, message: str) -> None:
        """Answer a ``ToolRequested``; ``message`` is passed to the model."""
        ...

    def answer_form(
        self, session: str, form: str, answers: Mapping[str, FormAnswer]
    ) -> None:
        """Answer a ``FormAsked``: a value for each field, several for a field
        that takes several."""
        ...

    def revert(self, session: str, message: str) -> Revert:
        """Stage going back to before ``message``, a question of the session's;
        the files are put back at once, the Conversation when it is kept."""
        ...

    def keep_revert(self, session: str) -> None:
        """Keep the staged revert: the later questions leave the Conversation."""
        ...

    def cancel_revert(self, session: str) -> None:
        """Drop the staged revert: the files it put back return."""
        ...

    def stop(self, session: str) -> None: ...

    def cut_in(self, session: str) -> None:
        """Stop the step under way and go on at once with what was sent."""
        ...

    def switch_model(self, session: str, model: ModelRef) -> None: ...

    def rename(self, session: str, title: str) -> None: ...

    def archive(self, session: str) -> None:
        """Keep a session, out of the way: it leaves the history."""
        ...

    def delete(self, session: str) -> None: ...

    def where(self, session: str) -> Path:
        """The folder a session runs in."""
        ...

    def move(self, session: str, directory: Path) -> None:
        """Carry on the session in another folder: its Project."""
        ...

    def active_sessions(self) -> frozenset[str]:
        """The Harness's own running sessions, even outside the history list."""
        ...

    def conversations(self) -> list[Past]:
        """The Harness's own sessions, newest first; other programs' are left out."""
        ...

    def history(self, session: str) -> list[PastTurn]: ...

    def attach_tools(self, name: str, command: list[str], directory: Path) -> None:
        """Run a tool server for every session; each of its tools still raises
        a ``ToolRequested`` before it runs."""
        ...

    def has_tools(self, name: str, directory: Path) -> bool:
        """Whether the tool server attached there still runs, which the Engine
        may forget when the folder goes idle."""
        ...

    def action(self, server: str, tool: str) -> str:
        """The action a ``ToolRequested`` names for one of a tool server's tools."""
        ...
