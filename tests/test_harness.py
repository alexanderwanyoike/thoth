"""The Harness: one session, a log of everything, and actions by tier."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from osiris.platform import FakeFileSystem, HttpError

from tests.every_pick import EVERY_PICK
from tests.opencode_call import opencode_call
from tests.same_copies import NO_STILLS, SAME_COPIES
from thoth.conversations import LoggedEngine
from thoth.engine import (
    Action,
    ActionFields,
    Answered,
    Attachment,
    AttachmentRefused,
    Event,
    Failed,
    FileChange,
    Finished,
    FormAnswer,
    FormAsked,
    FormField,
    ModelRef,
    Past,
    PastTurn,
    Question,
    Reply,
    Revert,
    Stopped,
    Text,
    Tokens,
    ToolCalled,
    ToolFinished,
    ToolRequested,
)
from thoth.harness import DENIED, REFUSED, Harness
from thoth.log import LOG_FILE, HarnessLog
from thoth.permissions import (
    Allowed,
    Answer,
    Asking,
    AskThePerson,
    AutoMode,
    Decision,
    Policies,
    Refused,
    RequestPolicy,
)
from thoth.picker import Entry, Reference

HOME = Path("/home/tester")
NOON = datetime(2026, 10, 17, 12, 0, tzinfo=UTC)
GPT = ModelRef("openai", "gpt-5.5")
OTHER_MODEL = ModelRef("deepseek", "deepseek-reasoner")
TOKENS = Tokens(input=10, output=4, reasoning=2, cache_read=0, cache_write=0)


@dataclass
class FakeEngine:
    started: list[ModelRef | None] = field(default_factory=list)
    directories: list[Path | None] = field(default_factory=list)
    sent: list[tuple[str, str]] = field(default_factory=list)
    withdrawn: list[tuple[str, str]] = field(default_factory=list)
    replies: list[tuple[str, str, Reply, str]] = field(default_factory=list)
    forms_answered: list[tuple[str, str, dict[str, FormAnswer]]] = field(
        default_factory=list
    )
    #: Why the Engine refuses a form's answer, if it does.
    form_refused: HttpError | None = None
    stopped: list[str] = field(default_factory=list)
    cut: list[str] = field(default_factory=list)
    reverted: list[tuple[str, str]] = field(default_factory=list)
    reverts_kept: list[str] = field(default_factory=list)
    reverts_cancelled: list[str] = field(default_factory=list)
    revert_gives: Revert = field(default_factory=lambda: Revert((), restorable=True))
    switched: list[tuple[str, ModelRef]] = field(default_factory=list)
    renamed: list[tuple[str, str]] = field(default_factory=list)
    moved: list[tuple[str, Path]] = field(default_factory=list)
    archived: list[str] = field(default_factory=list)
    deleted: list[str] = field(default_factory=list)
    attached: list[tuple[str, Path]] = field(default_factory=list)
    #: Folders the Engine let go of while idle, forgetting the tools there.
    unloaded: set[Path] = field(default_factory=set)
    past: list[PastTurn] = field(default_factory=list)
    referenced: list[tuple[str, tuple[Reference, ...]]] = field(default_factory=list)
    stream: list[Event] = field(default_factory=list)
    pictures: list[tuple[str, tuple[Attachment, ...]]] = field(default_factory=list)
    #: Why the Engine will not take an attachment, by its id.
    refusals: dict[str, str] = field(default_factory=dict)
    asked_about: list[tuple[tuple[str, ...], str | None, ModelRef | None, Path]] = (
        field(default_factory=list)
    )

    def start(
        self, model: ModelRef | None = None, directory: Path | None = None
    ) -> str:
        self.started.append(model)
        self.directories.append(directory)
        return f"ses_{len(self.started)}"

    def send(self, session: str, question: Question) -> str:
        self.sent.append((session, question.text))
        if question.references:
            self.referenced.append((session, question.references))
        if question.attachments:
            self.pictures.append((session, question.attachments))
        return f"msg_{len(self.sent)}"

    def refusal(
        self,
        attachments: tuple[Attachment, ...],
        session: str | None,
        model: ModelRef | None,
        folder: Path,
    ) -> str | None:
        self.asked_about.append(
            (tuple(a.id for a in attachments), session, model, folder)
        )
        return next(
            (self.refusals[a.id] for a in attachments if a.id in self.refusals), None
        )

    def withdraw(self, session: str, message: str) -> None:
        self.withdrawn.append((session, message))

    def as_stills(self, attachment: Attachment) -> bool:
        return attachment.kind == "video"

    def events(self, on_ready: Callable[[], None] | None = None) -> Iterator[Event]:
        if on_ready is not None:
            on_ready()
        return iter(self.stream)

    def reply(self, session: str, request: str, answer: Reply, message: str) -> None:
        self.replies.append((session, request, answer, message))

    def answer_form(
        self, session: str, form: str, answers: Mapping[str, FormAnswer]
    ) -> None:
        if self.form_refused is not None:
            raise self.form_refused
        self.forms_answered.append((session, form, dict(answers)))

    def stop(self, session: str) -> None:
        self.stopped.append(session)

    def cut_in(self, session: str) -> None:
        self.cut.append(session)

    def revert(self, session: str, message: str) -> Revert:
        self.reverted.append((session, message))
        return self.revert_gives

    def keep_revert(self, session: str) -> None:
        self.reverts_kept.append(session)

    def cancel_revert(self, session: str) -> None:
        self.reverts_cancelled.append(session)

    def switch_model(self, session: str, model: ModelRef) -> None:
        self.switched.append((session, model))

    def rename(self, session: str, title: str) -> None:
        self.renamed.append((session, title))

    def move(self, session: str, directory: Path) -> None:
        self.moved.append((session, directory))

    def archive(self, session: str) -> None:
        self.archived.append(session)

    def delete(self, session: str) -> None:
        self.deleted.append(session)

    def attach_tools(self, name: str, command: list[str], directory: Path) -> None:
        self.attached.append((name, directory))
        self.unloaded.discard(directory)

    def has_tools(self, name: str, directory: Path) -> bool:
        return (name, directory) in self.attached and directory not in self.unloaded

    def where(self, session: str) -> Path:
        for moved, folder in reversed(self.moved):
            if moved == session:
                return folder
        for index, directory in enumerate(self.directories, start=1):
            if session == f"ses_{index}" and directory is not None:
                return directory
        return POMODORO

    def history(self, session: str) -> list[PastTurn]:
        return self.past

    def active_sessions(self) -> frozenset[str]:
        return frozenset()

    def conversations(self) -> list[Past]:
        return [Past("ses_1", "hello", HOME, 1.0)]


POMODORO = HOME / "Code" / "pomodoro"


def harness(
    model: ModelRef | None = GPT,
    allowed: list[bool] | None = None,
) -> tuple[Harness, FakeEngine, FakeFileSystem]:
    engine, files = FakeEngine(), FakeFileSystem()
    log = HarnessLog(files, HOME / LOG_FILE, clock=lambda: NOON)
    subject = Harness(
        LoggedEngine(engine, log, set()),
        directory=HOME,
        tools=(("osiris", ["python3", "tool_server.py"]),),
        policy=lambda: policies.current(),
    )
    if model is not None:
        subject.use_model(None, model)
    setting = SimpleNamespace(auto_mode=lambda: bool(allowed and allowed[0]))
    policies = Policies(setting, AutoMode(subject, log), AskThePerson(log))
    return subject, engine, files


def asking_the_person(log: HarnessLog) -> Callable[[], RequestPolicy]:
    """Asking the person as the policy in force, as with Auto mode off."""
    person = AskThePerson(log)
    return lambda: person


def entries(files: FakeFileSystem) -> list[dict[str, object]]:
    return [json.loads(line) for line in files.read(HOME / LOG_FILE).splitlines()]


def test_the_first_question_opens_a_session_with_the_chosen_model() -> None:
    subject, engine, _ = harness()
    subject.ask(None, Question("hello"))
    assert engine.started == [GPT]
    assert engine.sent == [("ses_1", "hello")]


def test_later_questions_continue_the_same_conversation() -> None:
    subject, engine, _ = harness()
    subject.ask(None, Question("hello"))
    subject.ask("ses_1", Question("and again"))
    assert engine.started == [GPT]
    assert engine.sent == [("ses_1", "hello"), ("ses_1", "and again")]


REVIEW = Reference(Entry("skill", "review", "review", ""), start=0, end=7)


def test_what_was_picked_goes_with_the_question() -> None:
    subject, engine, _ = harness()
    subject.ask(None, Question("/review the timer", (REVIEW,)))
    assert engine.referenced == [("ses_1", (REVIEW,))]


SHOT = Attachment("a1", "image/png", "shot.png", Path("/kept/a1"), 2048)


def test_an_attachment_the_engine_refuses_stops_the_question_before_it_opens() -> None:
    """Nothing is sent and no Conversation is opened, so the person can send
    the question again without the picture, or with another model."""
    subject, engine, _ = harness()
    engine.refusals["a1"] = "GPT cannot see pictures"

    with pytest.raises(AttachmentRefused, match=r"^GPT cannot see pictures$"):
        subject.ask(None, Question("what is this?", attachments=(SHOT,)))

    assert engine.asked_about == [(("a1",), None, GPT, HOME)]
    assert (engine.started, engine.sent) == ([], [])


def test_the_engine_is_asked_about_the_conversation_a_picture_goes_to() -> None:
    """Each Conversation keeps its own model, whatever the default is now, so
    the Engine is told which Conversation, and asked once for all its
    pictures."""
    subject, engine, _ = harness()
    subject.ask(None, Question("hello"))
    subject.use_model(None, OTHER_MODEL)
    other = Attachment("a2", "image/png", "plan.png", Path("/kept/a2"), 4096)

    subject.ask("ses_1", Question("and these?", attachments=(SHOT, other)))

    assert engine.asked_about == [(("a1", "a2"), "ses_1", OTHER_MODEL, HOME)]


def test_what_was_picked_goes_with_a_message_sent_now() -> None:
    subject, engine, _ = harness()
    subject.ask(None, Question("hello"))
    subject.send_now("ses_1", Question("/review the timer", (REVIEW,)))
    assert engine.referenced == [("ses_1", (REVIEW,))]


def test_the_session_starts_in_the_harnesss_folder() -> None:
    subject, engine, _ = harness()
    subject.ask(None, Question("hello"))
    assert engine.directories == [HOME]


def test_without_a_chosen_model_the_engine_default_is_used() -> None:
    subject, engine, _ = harness(model=None)
    subject.ask(None, Question("hello"))
    assert engine.started == [None]


def test_what_is_sent_is_logged_with_the_time() -> None:
    subject, _, files = harness()
    subject.ask(None, Question("hello"))
    assert entries(files) == [
        {
            "time": "2026-10-17T12:00:00+00:00",
            "kind": "sent",
            "session": "ses_1",
            "text": "hello",
        }
    ]


def test_an_action_without_a_tier_is_held_and_logged_as_asked() -> None:
    subject, engine, files = harness()
    subject.ask(None, Question("hello"))
    subject.handle(ToolRequested("ses_1", "per_1", Action.COMMAND, ("ls /etc",)))
    assert engine.replies == []
    entry = entries(files)[-1]
    assert entry["kind"] == "asked"
    assert entry["action"] == Action.COMMAND
    assert entry["resources"] == ["ls /etc"]


@pytest.mark.parametrize(
    ("action", "resources"),
    [
        ("osiris_apply_theme", ("*",)),
        ("read", ("Code/pomodoro/main.py",)),
        ("edit", ("Code/pomodoro/main.py",)),
    ],
)
def test_whatever_the_engine_asks_about_waits_for_the_person(
    action: str, resources: tuple[str, ...]
) -> None:
    """The Engine's rules decided it should ask, so no tier of the Harness's
    answers in the person's place (ADR 0020)."""
    subject, engine, _ = harness()
    subject.ask(None, Question("make it calm"))
    decision = subject.handle(ToolRequested("ses_1", "per_1", action, resources))
    assert isinstance(decision, Asking)
    assert engine.replies == []


def test_an_action_outside_the_tier_waits_for_the_person() -> None:
    subject, engine, files = harness()
    subject.ask(None, Question("tidy up"))
    decision = subject.handle(
        ToolRequested("ses_1", "per_1", Action.COMMAND, ("ls",), "call_1", ("ls *",))
    )
    assert decision == Asking(
        "ses_1", "per_1", Action.COMMAND, ("ls",), "call_1", ("ls *",)
    )
    assert engine.replies == []
    assert entries(files)[-1]["kind"] == "asked"


def asked_to_list_etc() -> tuple[Harness, FakeEngine, FakeFileSystem]:
    subject, engine, files = harness()
    subject.ask(None, Question("what is in /etc"))
    subject.handle(
        ToolRequested(
            "ses_1", "per_1", Action.COMMAND, ("ls /etc",), "call_1", ("ls *",)
        )
    )
    return subject, engine, files


def test_allowing_once_runs_the_action() -> None:
    subject, engine, _ = asked_to_list_etc()
    decision = subject.answer("ses_1", "per_1", Answer.ONCE)
    assert engine.replies == [("ses_1", "per_1", Reply.ONCE, "")]
    assert decision == Allowed("ses_1", Action.COMMAND, ("ls /etc",), "call_1")


def test_a_card_left_open_when_its_answer_ends_answers_nothing() -> None:
    """The Engine has dropped the request; replying to it would only fail."""
    subject, engine, _ = asked_to_list_etc()
    subject.handle(Finished("ses_1"))
    assert subject.answer("ses_1", "per_1", Answer.ONCE) is None
    assert engine.replies == []


def test_denying_refuses_the_action_and_thoth_is_told() -> None:
    subject, engine, _ = asked_to_list_etc()
    decision = subject.answer("ses_1", "per_1", Answer.DENY)
    assert engine.replies == [("ses_1", "per_1", Reply.REJECT, REFUSED)]
    assert decision == Refused("ses_1", Action.COMMAND, ("ls /etc",), "call_1", DENIED)


def test_a_typed_reply_refuses_the_action_and_reaches_thoth() -> None:
    subject, engine, _ = asked_to_list_etc()
    decision = subject.answer(
        "ses_1", "per_1", Answer.DENY, reply="Look in /etc/osiris only"
    )
    assert engine.replies == [
        ("ses_1", "per_1", Reply.REJECT, "Look in /etc/osiris only")
    ]
    assert isinstance(decision, Refused)
    assert decision.reason == "You replied: Look in /etc/osiris only"


def test_always_allowing_leaves_the_engine_to_keep_allowing_it() -> None:
    """The Engine saves the rule for the Project, so the Harness keeps none and
    the Engine stops asking (ADR 0020)."""
    subject, engine, _ = asked_to_list_etc()
    decision = subject.answer("ses_1", "per_1", Answer.ALWAYS)
    assert engine.replies == [("ses_1", "per_1", Reply.ALWAYS, "")]
    assert isinstance(decision, Allowed)
    again = subject.handle(
        ToolRequested("ses_1", "per_2", Action.COMMAND, ("ls /usr",))
    )
    assert isinstance(again, Asking)


def test_a_form_the_person_answers_reaches_the_engine_and_is_logged() -> None:
    subject, engine, files = harness()
    subject.ask(None, Question("make it look like lavender at dusk"))
    subject.answer_form("ses_1", "frm_1", {"q0": "Deep dusk", "q1": ("Wallpaper",)})
    assert engine.forms_answered == [
        ("ses_1", "frm_1", {"q0": "Deep dusk", "q1": ("Wallpaper",)})
    ]
    entry = entries(files)[-1]
    assert (entry["kind"], entry["answers"]) == (
        "form-answered",
        {"q0": "Deep dusk", "q1": ["Wallpaper"]},
    )


def test_a_form_answer_the_engine_refuses_is_logged_and_says_why() -> None:
    """The form still waits at the Engine; the card must not be lost."""
    subject, engine, files = harness()
    subject.ask(None, Question("make it look like lavender at dusk"))
    engine.form_refused = HttpError(400, "Expected string array for form field: q1")
    why = subject.answer_form("ses_1", "frm_1", {"q1": "Clock"})
    assert why == "HTTP 400: Expected string array for form field: q1"
    entry = entries(files)[-1]
    assert (entry["kind"], entry["error"]) == ("form-answer-failed", why)


def test_a_card_waiting_in_one_conversation_holds_up_no_other() -> None:
    subject, engine, _ = asked_to_list_etc()
    subject.ask(None, Question("make it calm"))
    subject.handle(ToolRequested("ses_2", "per_2", "read", ("Code/pomodoro/a.py",)))
    subject.answer("ses_2", "per_2", Answer.ONCE)
    assert engine.replies == [("ses_2", "per_2", Reply.ONCE, "")]


def test_a_message_sent_while_busy_waits_and_can_be_withdrawn() -> None:
    subject, engine, files = harness()
    subject.ask(None, Question("count to sixty"))
    _, waiting = subject.ask("ses_1", Question("stop at ten"))
    assert waiting == "msg_2"
    subject.withdraw("ses_1", waiting)
    assert engine.withdrawn == [("ses_1", "msg_2")]
    assert entries(files)[-1]["kind"] == "withdrawn"


def test_an_allowed_action_is_passed_on_with_what_it_touches() -> None:
    subject, _, _ = harness(allowed=[True])
    subject.ask(None, Question("add a pause button"))
    decision = subject.handle(
        ToolRequested("ses_1", "per_1", "edit", ("Code/pomodoro/main.py",))
    )
    assert isinstance(decision, Allowed)
    assert decision.resources == ("Code/pomodoro/main.py",)


def test_a_denial_tells_the_model_the_person_said_no() -> None:
    """Commands and files are no longer out of reach, only this one was
    refused, so the model should not try it another way unasked."""
    assert "said no" in REFUSED
    assert "cannot run commands" not in REFUSED


def test_stopping_interrupts_the_conversation() -> None:
    subject, engine, _ = harness()
    subject.ask(None, Question("hello"))
    subject.stop("ses_1")
    assert engine.stopped == ["ses_1"]


def test_stopping_before_anything_was_asked_does_nothing() -> None:
    subject, engine, _ = harness()
    subject.stop(None)
    assert engine.stopped == []


def test_another_programs_sessions_are_left_alone() -> None:
    """opencode's event stream carries every session on the service, including
    ones its own terminal app opened. The Harness must not answer or log them."""
    subject, engine, files = harness()
    subject.ask(None, Question("hello"))
    elsewhere = ToolRequested("ses_tui", "per_9", Action.COMMAND, ("make",))
    assert subject.handle(elsewhere) is None
    subject.handle(Answered("ses_tui", GPT, TOKENS, cost=0.0))
    assert engine.replies == []
    assert [entry["kind"] for entry in entries(files)] == ["sent"]


def test_before_anything_is_asked_no_session_is_the_harnesss() -> None:
    subject, engine, files = harness()
    assert subject.handle(ToolRequested("ses_tui", "per_9", Action.COMMAND, ())) is None
    assert engine.replies == []
    assert not files.exists(HOME / LOG_FILE)


def test_a_new_model_before_any_question_opens_the_session_on_it() -> None:
    subject, engine, _ = harness(model=None)
    subject.use_model(None, GPT)
    subject.ask(None, Question("hello"))
    assert engine.started == [GPT]
    assert engine.switched == []


def test_a_new_model_mid_conversation_switches_the_open_session() -> None:
    subject, engine, _ = harness(model=None)
    subject.ask(None, Question("hello"))
    subject.use_model("ses_1", GPT)
    assert engine.switched == [("ses_1", GPT)]


def test_a_model_the_engine_could_not_switch_to_does_not_start_new_sessions() -> None:
    """Review of PR 197: the default was set before the switch failed."""
    subject, engine, _ = harness(model=GPT)
    subject.ask(None, Question("hello"))

    def refused(_session: str, _model: ModelRef) -> None:
        raise OSError("refused")

    engine.switch_model = refused
    with pytest.raises(OSError, match="refused"):
        subject.use_model("ses_1", GPT.at("high"))
    subject.ask(None, Question("again"))

    assert engine.started[-1] == GPT


@pytest.mark.parametrize(
    ("action", "resources"),
    [
        ("read", (".ssh/id_ed25519",)),
        ("read", ("Code/pomodoro/main.py",)),
        ("read", ("Code/pomodoro/../../.ssh/id_ed25519",)),
        ("edit", ("Code/pomodoro/main.py", ".bashrc")),
        (Action.OUTSIDE_FOLDER, ("/etc/*",)),
        ("edit", ("Code/pomodoro-evil/main.py",)),
        (Action.COMMAND, ("Code/pomodoro",)),
    ],
)
def test_files_are_asked_about_wherever_the_engine_asks(
    action: str, resources: tuple[str, ...]
) -> None:
    subject, engine, _ = harness()
    subject.ask(None, Question("add a pause button"))
    decision = subject.handle(ToolRequested("ses_1", "per_1", action, resources))
    assert isinstance(decision, Asking)
    assert engine.replies == []


def test_a_new_conversation_opens_a_new_session_on_its_first_question() -> None:
    subject, engine, _ = harness()
    subject.ask(None, Question("hello"))
    subject.ask(None, Question("something else"))
    assert engine.started == [GPT, GPT]
    assert engine.sent == [("ses_1", "hello"), ("ses_2", "something else")]


@pytest.mark.parametrize(
    "end", [Finished("ses_1"), Stopped("ses_1"), Failed("ses_1", "no account")]
)
def test_an_ended_conversations_events_are_still_passed_on(
    end: Event,
) -> None:
    subject, _, _ = harness()
    subject.ask(None, Question("hello"))
    subject.handle(end)
    assert subject.handle(Text("ses_1", "late text")) == Text("ses_1", "late text")


def test_a_session_still_working_after_a_new_conversation_is_still_served() -> None:
    """Its permission requests must still be answered, or it would hang."""
    subject, engine, _ = harness(allowed=[True])
    subject.ask(None, Question("make it calm"))
    decision = subject.handle(
        ToolRequested("ses_1", "per_1", "osiris_apply_theme", ("*",))
    )
    assert isinstance(decision, Allowed)
    assert engine.replies == [("ses_1", "per_1", Reply.ONCE, "")]


def test_the_first_question_names_the_session() -> None:
    subject, engine, _ = harness()
    subject.ask(None, Question("Make me a calm theme\nfor working late"))
    subject.ask("ses_1", Question("now warmer"))
    assert engine.renamed == [("ses_1", "Make me a calm theme")]


def test_a_past_conversation_is_resumed_in_its_own_session() -> None:
    subject, engine, _ = harness()
    engine.past = [PastTurn("make a timer", "Made it.", GPT)]
    assert subject.resume("ses_9") == engine.past
    subject.ask("ses_9", Question("add a pause button"))
    assert engine.started == []
    assert engine.sent == [("ses_9", "add a pause button")]
    assert subject.handle(Text("ses_9", "Done")) == Text("ses_9", "Done")


def test_the_harness_names_its_past_conversations() -> None:
    subject, _, _ = harness()
    assert subject.conversations() == [Past("ses_1", "hello", HOME, 1.0)]


def test_the_sessions_still_working_are_known() -> None:
    subject, _, _ = harness()
    assert subject.running == frozenset()
    subject.ask(None, Question("hello"))
    subject.ask(None, Question("something else"))
    assert subject.running == {"ses_1", "ses_2"}
    subject.handle(Finished("ses_1"))
    assert subject.running == {"ses_2"}


def test_reopening_a_session_still_working_keeps_it_running() -> None:
    subject, engine, _ = harness()
    subject.ask(None, Question("hello"))
    subject.resume("ses_1")
    assert subject.running == {"ses_1"}
    subject.stop("ses_1")
    assert engine.stopped == ["ses_1"]


def test_a_conversation_with_no_project_takes_its_programs_project() -> None:
    subject, engine, _ = harness()
    subject.ask(None, Question("build me a timer"))
    subject.worked_on("ses_1", POMODORO)
    assert engine.moved == [("ses_1", POMODORO)]


def test_a_conversation_in_a_project_stays_there() -> None:
    subject, engine, _ = harness()
    subject.ask(None, Question("build me a timer"))
    subject.worked_on("ses_1", POMODORO)
    subject.worked_on("ses_1", HOME / "Code" / "notes")
    assert engine.moved == [("ses_1", POMODORO)]


def test_a_program_worked_on_moves_only_its_conversation() -> None:
    """The drawer hears that a session worked on a Program after it ends,
    when the person may have moved to another Conversation."""
    subject, engine, _ = harness()
    subject.ask(None, Question("build me a timer"))
    subject.ask(None, Question("something else"))
    subject.worked_on("ses_1", POMODORO)
    assert engine.moved == [("ses_1", POMODORO)]
    assert subject.folder_of("ses_2") == HOME


def test_a_past_conversation_can_be_moved_into_a_project() -> None:
    subject, engine, _ = harness()
    subject.move("ses_old", POMODORO)
    assert engine.moved == [("ses_old", POMODORO)]


def test_a_conversation_moved_into_a_project_keeps_osiris_tools() -> None:
    """The history's pass moves a Conversation while it may still be
    answering; the Engine keeps the tool server per folder (#218)."""
    subject, engine, _ = harness()
    subject.ask(None, Question("build me a timer"))
    subject.move("ses_1", POMODORO)
    assert ("osiris", POMODORO) in engine.attached


def test_moving_the_conversation_on_screen_moves_where_it_runs() -> None:
    """The history's pass may move it mid-answer (#221)."""
    subject, _, _ = harness()
    subject.ask(None, Question("build me a timer"))
    subject.move("ses_1", POMODORO)
    assert subject.folder_of("ses_1") == POMODORO


def test_moving_another_conversation_leaves_the_one_on_screen_where_it_is() -> None:
    subject, _, _ = harness()
    subject.ask(None, Question("build me a timer"))
    subject.move("ses_old", POMODORO)
    assert subject.folder_of("ses_1") == HOME


def test_the_tools_are_attached_in_a_folder_before_a_session_moves_there() -> None:
    """A running answer moves between steps; the step after must find them."""
    subject, engine, _ = harness()
    subject.ask(None, Question("build me a timer"))
    attached_then: list[bool] = []
    engine.move = lambda _s, folder: attached_then.append(
        ("osiris", folder) in engine.attached
    )
    subject.move("ses_1", POMODORO)
    assert attached_then == [True]


def test_two_moves_into_one_folder_at_once_attach_the_tools_once() -> None:
    """At an answer's end the Harness's own move and the history's pass run
    on two threads; a second attach would stop the server mid-step."""
    import threading
    import time

    subject, engine, _ = harness()
    subject.ask(None, Question("build me a timer"))
    record = engine.attach_tools

    def slow(name: str, command: list[str], directory: Path) -> None:
        time.sleep(0.05)
        record(name, command, directory)

    engine.attach_tools = slow
    moves = [
        threading.Thread(target=subject.move, args=("ses_1", POMODORO))
        for _ in range(2)
    ]
    for move in moves:
        move.start()
    for move in moves:
        move.join()
    assert engine.attached.count(("osiris", POMODORO)) == 1


def test_any_conversation_says_which_folder_it_runs_in() -> None:
    """Asked of the Engine, so one answered off screen is found too (#219)."""
    subject, _, _ = harness()
    assert subject.folder_of("ses_9") == POMODORO


def test_a_new_conversation_can_start_in_a_project() -> None:
    subject, engine, _ = harness()
    subject.ask(None, Question("add a pause button"), directory=POMODORO)
    assert engine.directories == [POMODORO]


def test_a_new_conversation_with_no_project_starts_at_home() -> None:
    subject, engine, _ = harness()
    subject.ask(None, Question("hello"))
    assert engine.directories == [HOME]


def test_archiving_keeps_a_conversation_out_of_the_way() -> None:
    subject, engine, _ = harness()
    subject.archive("ses_old")
    assert engine.archived == ["ses_old"]


def test_deleting_erases_a_conversation_from_the_engine_and_the_log() -> None:
    subject, engine, files = harness()
    subject.ask(None, Question("hello"))
    subject.ask(None, Question("something else"))
    subject.delete("ses_1")
    assert engine.deleted == ["ses_1"]
    assert all(entry.get("session") != "ses_1" for entry in entries(files))
    assert any(entry.get("session") == "ses_2" for entry in entries(files))


def test_deleting_the_conversation_on_screen_starts_a_new_one() -> None:
    subject, engine, _ = harness()
    subject.ask(None, Question("hello"))
    subject.delete("ses_1")
    subject.ask(None, Question("again"))
    assert engine.sent[-1] == ("ses_2", "again")


def test_a_deleted_session_is_no_longer_running() -> None:
    subject, _, _ = harness()
    subject.ask(None, Question("hello"))
    subject.ask(None, Question("something else"))
    subject.delete("ses_1")
    assert subject.running == {"ses_2"}


def test_the_tools_are_attached_where_the_session_runs_once_each() -> None:
    subject, engine, _ = harness()
    subject.ask(None, Question("hello"))
    subject.ask("ses_1", Question("again"))
    subject.worked_on("ses_1", POMODORO)
    assert engine.attached == [("osiris", HOME), ("osiris", POMODORO)]


def with_both_servers() -> tuple[Harness, FakeEngine]:
    engine, files = FakeEngine(), FakeFileSystem()
    subject = Harness(
        engine,
        directory=HOME,
        policy=asking_the_person(
            HarnessLog(files, HOME / LOG_FILE, clock=lambda: NOON)
        ),
        tools=(("osiris", ["serve"]), ("osiris_harness", ["serve-own"])),
    )
    subject.use_model(None, GPT)
    return subject, engine


def test_every_tool_server_is_attached_where_the_session_runs() -> None:
    """The Osiris tools and the Harness's own tools run side by side."""
    subject, engine = with_both_servers()
    subject.ask(None, Question("hello"))
    assert engine.attached == [("osiris", HOME), ("osiris_harness", HOME)]


def test_only_the_server_the_engine_forgot_is_attached_again() -> None:
    """Attaching one still running would stop it under a tool call."""
    subject, engine = with_both_servers()
    subject.ask(None, Question("hello"))
    engine.attached.remove(("osiris_harness", HOME))
    subject.ask("ses_1", Question("again"))
    assert engine.attached == [("osiris", HOME), ("osiris_harness", HOME)]


def test_restarting_attaches_every_server_again() -> None:
    """Turning auto mode on or off restarts them, so the Harness's own tools
    tell the model what it may now run."""
    subject, engine = with_both_servers()
    subject.ask(None, Question("hello"))
    subject.restart_tools()
    assert engine.attached == [("osiris", HOME), ("osiris_harness", HOME)] * 2


def test_a_question_after_the_engine_forgot_the_tools_attaches_them_again() -> None:
    """The Engine unloads a folder left idle and forgets what was attached
    there; a running server is left alone, so no tool call is cut off."""
    subject, engine, _ = harness()
    subject.ask(None, Question("hello"))
    engine.unloaded.add(HOME)
    subject.ask("ses_1", Question("an hour later"))
    subject.ask("ses_1", Question("and again"))
    assert engine.attached == [("osiris", HOME), ("osiris", HOME)]


def test_a_resumed_conversation_runs_in_its_own_folder() -> None:
    subject, engine, _ = harness()
    subject.resume("ses_9")
    assert engine.attached == [("osiris", POMODORO)]
    assert subject.folder_of("ses_9") == POMODORO


def test_a_reply_the_engine_cannot_take_is_logged_and_the_conversation_goes_on() -> (
    None
):
    from osiris.platform import HttpError

    subject, engine, files = harness(allowed=[True])
    subject.ask(None, Question("hello"))

    def broken(*_args: object, **_kwargs: object) -> None:
        raise HttpError(500, "busy")

    engine.reply = broken
    decision = subject.handle(
        ToolRequested("ses_1", "per_1", "osiris_apply_theme", ("*",))
    )
    assert isinstance(decision, Allowed)
    assert "reply-failed" in [entry["kind"] for entry in entries(files)]


def test_a_refusal_names_the_ai_as_the_person_knows_it() -> None:
    """The model passes a refusal on in its own words; "the Harness" is only
    the project's word for it."""
    assert "Harness" not in REFUSED
    assert "Osiris" in REFUSED


def test_once_auto_mode_is_on_nothing_waits() -> None:
    allowed = [False]
    subject, engine, _ = harness(allowed=allowed)
    subject.ask(None, Question("what is in /etc"))
    asked = subject.handle(
        ToolRequested("ses_1", "per_1", Action.COMMAND, ("ls /etc",))
    )
    allowed[0] = True
    decision = subject.handle(
        ToolRequested("ses_1", "per_2", Action.COMMAND, ("ls /etc",))
    )
    assert isinstance(asked, Asking)
    assert engine.replies == [("ses_1", "per_2", Reply.ONCE, "")]
    assert decision == Allowed("ses_1", Action.COMMAND, ("ls /etc",))


def test_turning_auto_mode_on_allows_what_already_waits_on_a_card() -> None:
    """It is turned on when the cards pile up (review of #241)."""
    allowed = [False]
    subject, engine, _ = harness(allowed=allowed)
    subject.ask(None, Question("what is in /etc"))
    subject.handle(ToolRequested("ses_1", "per_1", Action.COMMAND, ("ls /etc",), "c1"))
    subject.handle(ToolRequested("ses_1", "per_2", Action.COMMAND, ("ls /usr",), "c2"))
    allowed[0] = True
    decisions = subject.allow_waiting()
    assert engine.replies == [
        ("ses_1", "per_1", Reply.ONCE, ""),
        ("ses_1", "per_2", Reply.ONCE, ""),
    ]
    assert decisions == [
        Allowed("ses_1", Action.COMMAND, ("ls /etc",), "c1"),
        Allowed("ses_1", Action.COMMAND, ("ls /usr",), "c2"),
    ]
    assert subject.allow_waiting() == []


def test_what_auto_mode_allows_is_logged_as_auto_mode() -> None:
    """So the log shows the person did not answer it themselves."""
    subject, _, files = harness(allowed=[True])
    subject.ask(None, Question("what is in /etc"))
    subject.handle(ToolRequested("ses_1", "per_1", Action.COMMAND, ("ls /etc",)))
    entry = entries(files)[-1]
    assert (entry["kind"], entry["by"]) == ("allowed", "auto mode")


def test_restarting_the_tools_attaches_them_again_where_they_run() -> None:
    """Each tool server reads what it may tell the model when it starts."""
    subject, engine, _ = harness()
    subject.ask(None, Question("hello"))
    subject.restart_tools()
    subject.ask(None, Question("add a pause button"), directory=POMODORO)
    assert engine.attached == [("osiris", HOME), ("osiris", HOME), ("osiris", POMODORO)]


def in_auto_mode() -> tuple[Harness, FakeEngine, FakeFileSystem]:
    return harness(allowed=[True])


def test_an_admin_request_belongs_to_the_session_running_sudo() -> None:
    subject, _, _ = in_auto_mode()
    subject.ask(None, Question("install cowsay"))
    subject.handle(
        ToolRequested(
            "ses_1", "per_1", Action.COMMAND, ("sudo pacman -S cowsay",), "call_1"
        )
    )
    assert subject.running_sudo() == "ses_1"


def test_a_sudo_command_the_engines_rules_allowed_still_finds_its_session() -> None:
    """Such a command never asks, so the Harness knows it only as a tool call."""
    subject, _, _ = harness()
    subject.ask(None, Question("install cowsay"))
    subject.handle(
        opencode_call("ses_1", "call_1", {"command": "sudo pacman -S cowsay"}, False)
    )
    assert subject.running_sudo() == "ses_1"


def test_the_sudo_check_reads_the_command_from_the_osiris_fields() -> None:
    """Another Engine names its input keys its own way; the adapter fills the
    fields, so the check reads only them."""
    subject, _, _ = harness()
    subject.ask(None, Question("install cowsay"))
    subject.handle(
        ToolCalled(
            "ses_1", "call_1", {}, False, fields=ActionFields(command="sudo true")
        )
    )
    assert subject.running_sudo() == "ses_1"


def test_a_sudo_called_beside_another_command_still_finds_its_session() -> None:
    """Seen on the Osiris VM: the model called sudo and a second command in
    one step, so the second was noted after the sudo."""
    subject, _, _ = harness()
    subject.ask(None, Question("install cowsay"))
    subject.handle(opencode_call("ses_1", "call_1", {"command": "sudo true"}, False))
    subject.handle(opencode_call("ses_1", "call_2", {"command": 'echo "$?"'}, False))
    assert subject.running_sudo() == "ses_1"


def test_in_auto_mode_a_sudo_allowed_beside_another_command_finds_its_session() -> None:
    subject, _, _ = in_auto_mode()
    subject.ask(None, Question("install cowsay"))
    subject.handle(
        ToolRequested("ses_1", "per_1", Action.COMMAND, ("sudo pacman -S x",), "c1")
    )
    subject.handle(ToolRequested("ses_1", "per_2", Action.COMMAND, ("ls /",), "c2"))
    assert subject.running_sudo() == "ses_1"


def test_a_sudo_allowed_with_no_call_is_left_to_its_tool_call() -> None:
    """No end ever names an empty call, so noting one would keep the sudo
    until the answer ends; its tool call is noted with its id anyway."""
    subject, _, _ = in_auto_mode()
    subject.ask(None, Question("install cowsay"))
    subject.handle(opencode_call("ses_1", "call_1", {"command": "sudo true"}, False))
    subject.handle(ToolRequested("ses_1", "per_1", Action.COMMAND, ("sudo true",)))
    subject.handle(ToolFinished("ses_1", "call_1", ""))
    assert subject.running_sudo() is None


def test_a_command_with_sudo_only_inside_a_word_is_no_admin_request() -> None:
    subject, _, _ = harness()
    subject.ask(None, Question("who may use sudo"))
    subject.handle(
        opencode_call("ses_1", "call_1", {"command": "cat /etc/sudoers"}, False)
    )
    assert subject.running_sudo() is None


def test_a_sudo_that_has_finished_is_no_sessions_admin_request() -> None:
    """Two Conversations can run at once: a sudo the other one starts, from a
    script with no sudo in its command, must not show its card here."""
    subject, _, _ = harness()
    subject.ask(None, Question("install cowsay"))
    subject.handle(opencode_call("ses_1", "call_1", {"command": "sudo true"}, False))
    subject.handle(ToolFinished("ses_1", "call_1", ""))
    assert subject.running_sudo() is None


def test_a_sudo_from_an_answer_that_ended_is_not_the_next_answers() -> None:
    """Stopped mid-call, the Engine may never say the call finished."""
    subject, _, _ = harness()
    subject.ask(None, Question("install cowsay"))
    subject.handle(opencode_call("ses_1", "call_1", {"command": "sudo true"}, False))
    subject.handle(Stopped("ses_1"))
    subject.ask("ses_1", Question("say hello"))
    assert subject.running_sudo() is None


def test_a_refused_sudo_is_no_sessions_admin_request() -> None:
    subject, _, _ = harness()
    subject.ask(None, Question("install cowsay"))
    subject.handle(
        ToolRequested(
            "ses_1", "per_1", Action.COMMAND, ("sudo pacman -S cowsay",), "call_1"
        )
    )
    assert subject.running_sudo() is None


def test_a_session_that_has_finished_has_no_admin_request() -> None:
    subject, _, _ = in_auto_mode()
    subject.ask(None, Question("install cowsay"))
    subject.handle(
        ToolRequested(
            "ses_1", "per_1", Action.COMMAND, ("sudo pacman -S cowsay",), "call_1"
        )
    )
    subject.handle(Finished("ses_1"))
    assert subject.running_sudo() is None


def test_of_two_sessions_running_sudo_the_latest_to_start_it_asks() -> None:
    subject, _, _ = in_auto_mode()
    subject.ask(None, Question("install cowsay"))
    subject.ask(None, Question("restart sshd"))
    subject.handle(
        ToolRequested(
            "ses_2", "per_1", Action.COMMAND, ("sudo systemctl stop x",), "call_1"
        )
    )
    subject.handle(
        ToolRequested(
            "ses_1", "per_2", Action.COMMAND, ("sudo pacman -S cowsay",), "call_2"
        )
    )
    assert subject.running_sudo() == "ses_1"


def test_a_sudo_command_is_known_before_the_engine_is_told_to_run_it() -> None:
    """The helper can ask as soon as the command starts, which is as soon as
    the Engine has the reply."""
    subject, engine, _ = in_auto_mode()
    subject.ask(None, Question("install cowsay"))
    seen: list[str | None] = []
    engine.reply = lambda *_args, **_kwargs: seen.append(subject.running_sudo())
    subject.handle(
        ToolRequested(
            "ses_1", "per_1", Action.COMMAND, ("sudo pacman -S cowsay",), "call_1"
        )
    )
    assert seen == ["ses_1"]


def test_going_back_keeps_the_engines_revert() -> None:
    subject, engine, _ = harness()
    subject.ask(None, Question("make y.txt"))
    subject.handle(Finished("ses_1"))
    change = FileChange("y.txt", "deleted", 0, 1, "-y\n")
    engine.revert_gives = Revert((change,), restorable=True)
    assert subject.go_back("ses_1", "msg_1") == Revert((change,), restorable=True)
    assert engine.reverted == [("ses_1", "msg_1")]
    assert engine.reverts_kept == ["ses_1"]


def test_where_the_files_cannot_be_restored_nothing_goes_back() -> None:
    """Rather than the Conversation going back while its files stay changed."""
    subject, engine, _ = harness()
    subject.ask(None, Question("make y.txt"))
    subject.handle(Finished("ses_1"))
    engine.revert_gives = Revert((), restorable=False)
    assert subject.go_back("ses_1", "msg_1").restorable is False
    assert engine.reverts_kept == []
    assert engine.reverts_cancelled == ["ses_1"]


def test_a_conversation_still_answering_does_not_go_back() -> None:
    """The Engine refuses a revert while the session runs (opencode 2.2.4)."""
    subject, engine, _ = harness()
    subject.ask(None, Question("make y.txt"))
    assert subject.go_back("ses_1", "msg_1") is None
    assert engine.reverted == []


def test_a_session_the_engine_says_is_busy_does_not_go_back() -> None:
    """One the Harness did not start may still be answering (opencode 2.2.4
    answers 409 then); it is told as still answering, not as a failure."""
    from osiris.platform import HttpError

    subject, engine, _ = harness()
    subject.resume("ses_9")

    def busy(*_args: object) -> Revert:
        raise HttpError(409, "Session is busy")

    engine.revert = busy
    assert subject.go_back("ses_9", "msg_1") is None


def test_sending_now_steers_the_message_in_and_cuts_in() -> None:
    subject, engine, files = harness()
    subject.ask(None, Question("count to sixty"))
    message = subject.send_now("ses_1", Question("stop, count to ten"))
    assert message == "msg_2"
    assert engine.sent[-1] == ("ses_1", "stop, count to ten")
    assert engine.cut == ["ses_1"]
    assert [e["kind"] for e in entries(files)[-2:]] == ["sent", "cut-in"]


def test_the_stop_cutting_in_causes_leaves_the_session_working() -> None:
    """The Engine resumes it at once with the message; its events must still
    reach it, even off screen."""
    subject, _, _ = harness()
    subject.ask(None, Question("count to sixty"))
    subject.send_now("ses_1", Question("stop, count to ten"))
    subject.handle(Stopped("ses_1"))
    assert subject.running == {"ses_1"}
    subject.handle(Stopped("ses_1"))
    assert subject.running == frozenset()


def test_an_answer_that_ends_before_the_cut_in_lands_takes_no_later_stop() -> None:
    """The answer finished on its own as the person cut in: the next stop the
    person makes must still end the session."""
    subject, _, _ = harness()
    subject.ask(None, Question("count to sixty"))
    subject.send_now("ses_1", Question("stop, count to ten"))
    subject.handle(Finished("ses_1"))
    subject.ask("ses_1", Question("count to five"))
    subject.handle(Stopped("ses_1"))
    assert subject.running == frozenset()


def test_sending_now_with_nothing_running_does_not_cut_in() -> None:
    """There is no step to stop, and no stop would come to resume through."""
    subject, engine, _ = harness()
    subject.ask(None, Question("count to sixty"))
    subject.handle(Finished("ses_1"))
    subject.send_now("ses_1", Question("and to ten"))
    assert engine.cut == []


def test_after_a_reconnect_the_next_question_continues_on_the_new_engine() -> None:
    """The Engine keeps its sessions when its service restarts, so the
    Conversation goes on; only the connection is new."""
    subject, _, _ = harness()
    subject.ask(None, Question("hello"))
    restarted = FakeEngine()

    subject.reconnect(restarted, restarted=True)
    subject.ask("ses_1", Question("and again"))

    assert restarted.started == []
    assert restarted.sent == [("ses_1", "and again")]


def test_a_reconnect_forgets_the_answers_the_old_service_was_running() -> None:
    subject, _, _ = harness()
    subject.ask(None, Question("hello"))
    assert subject.running == {"ses_1"}

    subject.reconnect(FakeEngine(), restarted=True)

    assert subject.running == frozenset()


def test_a_reconnect_attaches_the_tool_servers_to_the_new_service() -> None:
    subject, _, _ = harness()
    subject.ask(None, Question("hello"))
    restarted = FakeEngine()

    subject.reconnect(restarted, restarted=True)
    subject.ask("ses_1", Question("and again"))

    assert ("osiris", HOME) in restarted.attached


def test_a_restart_forgets_the_actions_held_for_the_person() -> None:
    """The old service took its requests with it; nothing is left to answer."""
    subject, _, _ = asked_to_list_etc()
    restarted = FakeEngine()

    subject.reconnect(restarted, restarted=True)

    assert subject.answer("ses_1", "per_1", Answer.ONCE) is None
    assert restarted.replies == []


def test_a_reconnect_to_the_same_service_keeps_what_it_still_runs() -> None:
    """The event stream can end while the service runs on, and then the
    answers under way and the actions held for the person are still live."""
    subject, _, _ = asked_to_list_etc()
    same = FakeEngine()

    subject.reconnect(same, restarted=False)

    assert subject.running == {"ses_1"}
    subject.answer("ses_1", "per_1", Answer.ONCE)
    assert same.replies == [("ses_1", "per_1", Reply.ONCE, "")]


def test_a_question_asked_before_the_engine_connects_waits_until_it_does() -> None:
    """The window asks off its main loop, so the question can wait for the
    Engine, then go to it once it connects."""
    stand_in, engine = FakeEngine(), FakeEngine()
    subject = Harness(
        stand_in,
        directory=HOME,
        policy=asking_the_person(HarnessLog(FakeFileSystem(), HOME / LOG_FILE)),
        connected=False,
    )
    subject.use_model(None, GPT)
    asking = threading.Thread(
        target=subject.ask, args=(None, Question("hello")), daemon=True
    )

    asking.start()
    asking.join(timeout=0.2)
    waited = asking.is_alive()
    subject.reconnect(engine, restarted=True)
    asking.join(timeout=5)

    assert waited
    assert stand_in.sent == []
    assert engine.sent == [("ses_1", "hello")]


def test_questions_for_two_new_conversations_wait_for_the_engine() -> None:
    """Two unnamed Conversations must each open their own Engine session."""
    engine = FakeEngine()
    subject = not_yet_connected()
    original_start = engine.start

    def slow_start(*args: object, **kwargs: object) -> str:
        time.sleep(0.05)
        return original_start(*args, **kwargs)

    engine.start = slow_start
    asking = [
        threading.Thread(target=subject.ask, args=(None, Question(text)), daemon=True)
        for text in ("first", "second")
    ]
    for thread in asking:
        thread.start()

    subject.reconnect(engine, restarted=True)
    for thread in asking:
        thread.join(timeout=5)

    assert len(engine.started) == 2
    assert sorted(session for session, _ in engine.sent) == ["ses_1", "ses_2"]


def test_questions_held_until_the_engine_connects_go_in_the_order_asked() -> None:
    """The first one names the Conversation and the Engine gets it first.
    Repeated, as the threads are released together and one order can come
    by chance."""
    for _ in range(10):
        engine = FakeEngine()
        subject = not_yet_connected()
        asking = []
        for text in ("first", "second"):
            thread = threading.Thread(
                target=subject.ask, args=(None, Question(text)), daemon=True
            )
            thread.start()
            asking.append(thread)
            time.sleep(0.01)

        subject.reconnect(engine, restarted=True)
        for thread in asking:
            thread.join(timeout=5)

        assert engine.renamed == [("ses_1", "first"), ("ses_2", "second")]
        assert [text for _, text in engine.sent] == ["first", "second"]


def not_yet_connected() -> Harness:
    """A Harness built before the Engine connects, on a stand-in Engine."""
    subject = Harness(
        FakeEngine(),
        directory=HOME,
        policy=asking_the_person(HarnessLog(FakeFileSystem(), HOME / LOG_FILE)),
        connected=False,
    )
    subject.use_model(None, GPT)
    return subject


def test_a_request_is_answered_by_the_policy_in_force() -> None:
    engine = FakeEngine()
    decided = Allowed("ses_1", Action.COMMAND, ("ls /etc",), "call_1")
    asked: list[ToolRequested] = []

    class Policy:
        def request(self, requested: ToolRequested) -> Allowed:
            asked.append(requested)
            return decided

        def came_into_force(self) -> list[Decision]:
            return []

    policy = Policy()
    subject = Harness(engine, directory=HOME, policy=lambda: policy)
    subject.use_model(None, GPT)
    subject.ask(None, Question("hello"))
    requested = ToolRequested("ses_1", "per_1", Action.COMMAND, ("ls /etc",), "call_1")

    assert subject.handle(requested) is decided
    assert asked == [requested]


def test_the_harness_leaves_what_crosses_the_engine_port_to_the_logged_engine() -> None:
    """Thoth ADR 0006: on a bare Engine it writes none of it."""
    engine, files = FakeEngine(), FakeFileSystem()
    log = HarnessLog(files, HOME / LOG_FILE, clock=lambda: NOON)
    subject = Harness(engine, directory=HOME, policy=asking_the_person(log))
    subject.use_model(None, GPT)

    subject.ask(None, Question("count to sixty"))
    subject.send_now("ses_1", Question("stop at ten"))
    subject.withdraw("ses_1", "msg_2")
    subject.answer_form("ses_1", "frm_1", {"q0": "Deep dusk"})
    for event in (
        Answered("ses_1", GPT, TOKENS, cost=0.0),
        opencode_call("ses_1", "call_1", {"query": "x"}, executed=True),
        Failed("ses_1", "no account connected"),
        Stopped("ses_1"),
    ):
        subject.handle(event)
    subject.delete("ses_1")

    assert engine.cut == ["ses_1"]
    assert not files.exists(HOME / LOG_FILE)


def test_the_harness_leaves_refused_replies_and_form_answers_to_the_logged_engine() -> (
    None
):
    """It wrote both itself when the Engine refused them."""
    engine, files = FakeEngine(), FakeFileSystem()
    log = HarnessLog(files, HOME / LOG_FILE, clock=lambda: NOON)
    subject = Harness(engine, directory=HOME, policy=asking_the_person(log))
    subject.use_model(None, GPT)
    subject.ask(None, Question("what is in /etc"))

    def busy(*_args: object) -> None:
        raise HttpError(500, "busy")

    engine.reply = busy
    engine.form_refused = HttpError(400, "Expected string array")
    subject.allow_once(ToolRequested("ses_1", "per_1", Action.READ, ("/etc",)))
    why = subject.answer_form("ses_1", "frm_1", {"q1": "Clock"})

    assert why == "HTTP 400: Expected string array"
    logged = entries(files) if files.exists(HOME / LOG_FILE) else []
    kinds = [entry["kind"] for entry in logged]
    assert "reply-failed" not in kinds
    assert "form-answer-failed" not in kinds


def test_stopping_one_conversation_leaves_another_running() -> None:
    subject, engine, _ = harness()
    subject.ask(None, Question("first"))
    subject.ask(None, Question("second"))

    subject.stop("ses_1")
    subject.handle(Stopped("ses_1"))

    assert engine.stopped == ["ses_1"]
    assert subject.running == {"ses_2"}
    assert subject.handle(Text("ses_2", "still working")) == Text(
        "ses_2", "still working"
    )


def test_asking_without_a_conversation_returns_the_id_in_the_given_folder() -> None:
    subject, engine, _ = harness()

    session, message = subject.ask(None, Question("hello"), directory=POMODORO)

    assert (session, message) == ("ses_1", "msg_1")
    assert engine.directories == [POMODORO]
    assert engine.sent == [(session, "hello")]


def test_asking_sending_now_withdrawing_and_model_choice_name_their_conversation() -> (
    None
):
    subject, engine, _ = harness()
    first, _ = subject.ask(None, Question("first"), directory=HOME)
    second, _ = subject.ask(None, Question("second"), directory=POMODORO)

    _, queued = subject.ask(first, Question("follow up"))
    subject.withdraw(first, queued)
    subject.send_now(first, Question("change of plan"))
    subject.use_model(first, GPT)

    assert engine.sent[-2:] == [(first, "follow up"), (first, "change of plan")]
    assert engine.withdrawn == [(first, queued)]
    assert engine.cut == [first]
    assert engine.switched == [(first, GPT)]
    assert subject.running == {first, second}
    assert subject.folder_of(first) == HOME
    assert subject.folder_of(second) == POMODORO


def test_asking_jobs_open_and_send_conversations_in_arrival_order() -> None:
    from thoth.conversations import Ask, Conversation

    subject, engine, _ = harness()
    start = engine.start
    first_started, release, second_started = (threading.Event() for _ in range(3))

    def slow_start(model=None, directory=None):
        if directory == HOME:
            first_started.set()
            release.wait(timeout=5)
        else:
            second_started.set()
        return start(model, directory)

    engine.start = slow_start
    reports = SimpleNamespace(report=lambda _change: None)
    ask = Ask(subject, reports, SAME_COPIES, NO_STILLS, EVERY_PICK)
    first, second = Conversation(folder=HOME), Conversation(folder=POMODORO)
    threads = [
        threading.Thread(
            target=ask.ask,
            args=(conversation, conversation.asked(text), Question(text)),
        )
        for conversation, text in ((first, "first"), (second, "second"))
    ]
    threads[0].start()
    assert first_started.wait(timeout=5)
    threads[1].start()
    overtook = second_started.wait(timeout=0.2)
    release.set()
    for thread in threads:
        thread.join(timeout=5)

    assert not overtook
    assert engine.sent == [("ses_1", "first"), ("ses_2", "second")]


def test_recovery_follows_only_our_active_sessions():
    engine = FakeEngine()
    engine.active_sessions = lambda: frozenset({"ses_prior", "ses_other"})
    log = HarnessLog(FakeFileSystem(), HOME / LOG_FILE, clock=lambda: NOON)
    harness = Harness(engine, directory=HOME, policy=asking_the_person(log))
    harness.resume("ses_prior")
    assert harness.restore_running() == frozenset({"ses_prior"})
    assert harness.running == frozenset({"ses_prior"})


def test_recovered_request_repeated_by_the_stream_is_not_opened_or_answered_twice():
    subject, engine, _ = harness()
    subject.ask(None, Question("hello"))
    request = ToolRequested("ses_1", "request", Action.COMMAND, ("ls",))
    assert isinstance(subject.handle(request), Asking)
    assert subject.handle(request) is None
    assert isinstance(subject.answer("ses_1", "request", Answer.ONCE), Allowed)
    assert subject.handle(request) is None
    assert subject.answer("ses_1", "request", Answer.ONCE) is None
    assert engine.replies == [("ses_1", "request", Reply.ONCE, "")]


def test_a_recovered_form_repeated_by_the_stream_is_not_opened_again():
    subject, _, _ = harness()
    subject.ask(None, Question("hello"))
    form = FormAsked("ses_1", "form", (FormField("name", "Name", "Which?"),))
    assert subject.handle(form) == form
    assert subject.handle(form) is None
    assert subject.answer_form("ses_1", "form", {"name": "Timer"}) is None
    assert subject.handle(form) is None


def test_a_failed_policy_read_does_not_lose_a_waiting_card():
    attempted = []

    def decide(request):
        attempted.append(request)
        if len(attempted) == 1:
            raise OSError("Policy not ready")
        return Asking(
            request.session, request.request, request.action, request.resources
        )

    subject = Harness(
        FakeEngine(), directory=HOME, policy=lambda: SimpleNamespace(request=decide)
    )
    subject.ask(None, Question("hello"))
    request = ToolRequested("ses_1", "request", Action.COMMAND, ("ls",))
    with pytest.raises(OSError, match="Policy not ready"):
        subject.handle(request)
    assert isinstance(subject.handle(request), Asking)


def test_restore_running_does_not_return_sessions_that_the_engine_no_longer_runs():
    subject, engine, _ = harness()
    engine.active_sessions = lambda: frozenset({"ses_prior"})
    subject.resume("ses_prior")
    assert subject.restore_running() == frozenset({"ses_prior"})
    engine.active_sessions = frozenset
    assert subject.restore_running() == frozenset()


def test_failed_approval_can_be_reopened_by_authoritative_restoration_only():
    subject, engine, _ = harness()
    subject.ask(None, Question("hello"))
    request = ToolRequested("ses_1", "request", Action.COMMAND, ("ls",))
    assert isinstance(subject.handle(request), Asking)
    original = engine.reply

    def failed(*_):
        raise HttpError(500, "busy")

    engine.reply = failed
    subject.answer("ses_1", "request", Answer.ONCE)
    assert engine.replies == []
    assert subject.handle(request) is None
    engine.reply = original
    assert isinstance(subject.restore_waiting(request), Asking)
    assert isinstance(subject.answer("ses_1", "request", Answer.ONCE), Allowed)
    assert engine.replies == [("ses_1", "request", Reply.ONCE, "")]


def test_a_form_whose_answer_failed_on_its_way_can_be_reopened_by_restoration():
    """A failed reply is not proof the Engine took the answer: if the Engine
    still waits on the form, restoring it must show the card again."""
    import pytest

    subject, engine, _ = harness()
    subject.ask(None, Question("hello"))
    form = FormAsked("ses_1", "que_1", ())
    assert subject.handle(form) == form
    engine.form_refused = TimeoutError("the Engine took too long")
    with pytest.raises(TimeoutError):
        subject.answer_form("ses_1", "que_1", {})
    assert subject.handle(form) is None
    assert subject.restore_waiting(form) == form


def test_the_harness_asks_the_engine_whether_a_video_goes_as_stills() -> None:
    """Written after the code: the Harness and the logged Engine only pass
    the question on."""
    subject, _engine, _files = harness()
    video = Attachment("v1", "video/webm", "bug.webm", HOME / "v1", 9)
    picture = Attachment("a1", "image/png", "shot.png", HOME / "a1", 9)

    assert subject.as_stills(video)
    assert not subject.as_stills(picture)


def test_asking_how_a_video_goes_waits_for_the_engine_to_connect() -> None:
    """Review of #198: the stand-in Engine refused, so a question with a
    picture sent before the first connect failed instead of waiting."""

    class StandIn(FakeEngine):
        def as_stills(self, attachment: Attachment) -> bool:
            raise RuntimeError("The Engine has not connected yet.")

    subject = Harness(
        StandIn(),
        directory=HOME,
        policy=asking_the_person(HarnessLog(FakeFileSystem(), HOME / LOG_FILE)),
        connected=False,
    )
    engine = FakeEngine()
    answers: list[bool] = []
    video = Attachment("v1", "video/webm", "clip.webm", HOME / "clip.webm", 4)
    asking = threading.Thread(
        target=lambda: answers.append(subject.as_stills(video)), daemon=True
    )
    asking.start()
    time.sleep(0.05)
    assert answers == []

    subject.reconnect(engine, restarted=True)
    asking.join(timeout=5)

    assert answers == [True]
