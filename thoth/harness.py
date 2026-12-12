"""The Harness: its Conversations, on whichever Engine it is given."""

from __future__ import annotations

import re
import threading
from collections.abc import Callable, Iterator, Mapping, MutableMapping, Sequence
from contextlib import contextmanager
from pathlib import Path

from thoth.engine import (
    Action,
    Delivered,
    EngineBusy,
    EngineCalls,
    EngineError,
    Event,
    Failed,
    Finished,
    FormAnswer,
    FormAsked,
    ModelRef,
    Opening,
    Past,
    PastTurn,
    Reply,
    Revert,
    Stopped,
    ToolCalled,
    ToolFinished,
    ToolRequested,
)
from thoth.permissions import (
    Allowed,
    Answer,
    Asking,
    Decision,
    Refused,
    RequestPolicy,
)
from thoth.picker import Reference
from thoth.titles import title_of

#: Passed to the model with every action the person denies.
REFUSED = (
    "The person said no to this. Do not try it another way without asking "
    "them; tell them what you wanted to do and why, and ask how Osiris should "
    "go on."
)


_SUDO = re.compile(r"\bsudo\b")


#: The rule a step the person denied shows.
DENIED = "You said no"


class Harness:
    def __init__(
        self,
        engine: EngineCalls,
        *,
        directory: Path,
        policy: Callable[[], RequestPolicy],
        tools: Sequence[tuple[str, list[str]]] = (),
        connected: bool = True,
    ) -> None:
        """``directory`` is where a Conversation with no Project runs. A
        Harness built before the Engine connects holds questions until the
        first reconnect."""
        self._engine = engine
        self._connected = threading.Event()
        #: Questions take turns in the order asked (Thoth ADR 0005).
        self._turns = threading.Condition()
        self._asked = 0
        self._serving = 0
        if connected:
            self._connected.set()
        #: Where a Conversation with no Project runs.
        self._home = directory
        #: The tool servers, by name and command, which the Engine keeps per folder.
        self._tools = tuple(tools)
        self._tools_in: set[Path] = set()
        #: Moves run off the main loop, two at once at an answer's end.
        self._attaching = threading.Lock()
        #: A restart of the tool servers held until no answer runs.
        self._restart_when_idle = False
        self._folders: dict[str, Path] = {}
        self._running: set[str] = set()
        #: How a request is answered now: Auto mode or asking the person.
        self._policy = policy
        #: Sudo commands called and not yet finished, by session and call:
        #: when each was noted, counted across sessions.
        self._sudo_calls: dict[tuple[str, str], int] = {}
        self._sudo_noted = 0
        #: Sessions cut in on: the stop that follows resumes at once.
        self._cutting_in: set[str] = set()
        #: Actions held for the person, by session and request.
        self._waiting: dict[tuple[str, str], Asking] = {}
        self._seen_requests: dict[str, set[tuple[str, str]]] = {}
        self._failed_replies: dict[str, set[str]] = {}
        self._request_lock = threading.Lock()

    def ask(
        self,
        session: str | None,
        text: str,
        references: tuple[Reference, ...] = (),
        *,
        opening: Opening | None = None,
        opened: Callable[[str], None] | None = None,
    ) -> tuple[str, str]:
        """Send a question, opening a Conversation if none is named.
        Return the Conversation and message IDs."""
        with self._turns:
            turn = self._asked
            self._asked += 1
        self._connected.wait()
        with self._in_turn(turn):
            if session is None:
                session = self._start(text, opening or Opening(), opened)
            else:
                folder = self.known_folder(session) or self.folder_of(session)
                self._ready(folder)
                self._folders[session] = folder
            self._running.add(session)
            return session, self._engine.send(session, text, references)

    def _start(
        self, text: str, opening: Opening, opened: Callable[[str], None] | None
    ) -> str:
        directory = opening.directory or self._home
        self._ready(directory)
        session = self._engine.start(opening.model, directory)
        self._folders[session] = directory
        if opened is not None:
            opened(session)
        self._engine.rename(session, title_of(text))
        return session

    @contextmanager
    def _in_turn(self, turn: int) -> Iterator[None]:
        with self._turns:
            self._turns.wait_for(lambda: self._serving == turn)
        try:
            yield
        finally:
            with self._turns:
                self._serving += 1
                self._turns.notify_all()

    def send_now(
        self, session: str, text: str, references: tuple[Reference, ...] = ()
    ) -> str:
        """Send while a Conversation works, going on with it at once: the
        Engine stops the step under way or steers the message into it."""
        working = session in self._running
        _, message = self.ask(session, text, references)
        if working:
            # Marked first: the Stopped can come before cut_in returns.
            self._cutting_in.add(session)
            stops = False
            try:
                stops = self._engine.cut_in(session)
            finally:
                if not stops:
                    self._cutting_in.discard(session)
        return message

    def withdraw(self, session: str, message: str) -> None:
        """Take back a message still waiting in the named Conversation."""
        self._engine.withdraw(session, message)

    @property
    def running(self) -> frozenset[str]:
        return frozenset(self._running)

    def active_sessions(self) -> frozenset[str]:
        return self._engine.active_sessions()

    def restore_running(self, active: frozenset[str] | None = None) -> frozenset[str]:
        found = (self.active_sessions() if active is None else active).intersection(
            self._folders
        )
        self._running.update(found)
        return found

    def known_folder(self, session: str) -> Path | None:
        """The last known folder of a followed Conversation, without Engine I/O."""
        return self._folders.get(session)

    def folder_of(self, session: str) -> Path:
        """Where a Conversation runs, as the Engine has it."""
        return self._engine.where(session)

    def conversations(self) -> list[Past]:
        return self._engine.conversations()

    def _ready(self, directory: Path) -> None:
        with self._attaching:
            for name, command in self._tools:
                if directory in self._tools_in and self._engine.has_tools(
                    name, directory
                ):
                    continue
                self._engine.attach_tools(name, command, directory)
            self._tools_in.add(directory)

    def reconnect(
        self,
        engine: EngineCalls,
        *,
        restarted: bool,
        ours: Callable[[str], bool] = lambda _session: True,
    ) -> None:
        """Go on with a new connection to the Engine: the service keeps
        its sessions. A restarted service took with it the
        answers it was running, the actions held for the person and its tool
        servers; one that ran on still holds them. Only the Conversations
        ``ours`` names were on the Engine that connected."""
        with self._attaching:
            self._engine = engine
            if restarted:
                self._tools_in.clear()
        if restarted:
            self._forget(ours)
            self._restart_when_idle = False
        # Only now, so a question held until the first connect is not cleared.
        self._connected.set()

    def _forget(self, ours: Callable[[str], bool]) -> None:
        # Copied in one step first: asking threads and the main loop change
        # these while a restart is read on the Engine's thread.
        for sessions in (self._running, self._cutting_in):
            sessions.difference_update([s for s in list(sessions) if ours(s)])
        _drop(self._waiting, lambda key: ours(key[0]))
        _drop(self._sudo_calls, lambda key: ours(key[0]))
        with self._request_lock:
            _drop(self._seen_requests, ours)
            _drop(self._failed_replies, ours)

    def restart_tools(self) -> None:
        """Attach every tool server again in the folders in use."""
        folders = sorted(self._tools_in)
        self._tools_in.clear()
        for folder in folders:
            self._ready(folder)

    def restart_tools_once_idle(self) -> None:
        """Restart the tool servers now, or once no answer runs: a restart
        stops any tool call under way."""
        if self._running:
            self._restart_when_idle = True
        else:
            self.restart_tools()

    def resume(self, session: str) -> list[PastTurn]:
        """Continue a past Conversation, in its folder; returns what was said."""
        directory = self._engine.where(session)
        self._folders[session] = directory
        self._ready(directory)
        return self._engine.history(session)

    def archive(self, session: str) -> None:
        self._engine.archive(session)

    def delete(self, session: str) -> None:
        """Erase a Conversation; what it did stays done (CONTEXT.md)."""
        self._engine.delete(session)
        self._running.discard(session)
        self._folders.pop(session, None)

    def worked_on(self, session: str, folder: Path) -> None:
        """A Conversation with no Project takes the Project of the first Program
        it works on; one already in a Project stays there (CONTEXT.md)."""
        if self.folder_of(session) == self._home:
            self.move(session, folder)

    def move(self, session: str, folder: Path) -> None:
        self._ready(folder)
        self._engine.move(session, folder)
        if session in self._folders:
            self._folders[session] = folder

    def go_back(self, session: str, message: str) -> Revert | None:
        """Go back to before ``message``: its files and the Conversation, which
        drops that question and those after it. None while the session is
        still answering, which the Engine refuses."""
        if session in self._running:
            return None
        try:
            revert = self._engine.revert(session, message)
        except EngineBusy:
            return None
        if not revert.restorable:
            self._engine.cancel_revert(session)
            return revert
        self._engine.keep_revert(session)
        return revert

    def switch_model(self, session: str, model: ModelRef) -> None:
        """Answer the named Conversation on ``model`` from its next question."""
        self._engine.switch_model(session, model)

    def stop(self, session: str | None) -> None:
        if session is not None:
            self._engine.stop(session)

    def running_sudo(self) -> str | None:
        """The session an admin request is for: of those running, the one
        with a sudo command still running, the latest to run it first."""
        # Asked on the main loop while handle() runs on the Engine's thread:
        # copied first, so neither changes under the loop.
        calls, running = dict(self._sudo_calls), set(self._running)
        asking = [
            (noted, session)
            for (session, _call), noted in calls.items()
            if session in running
        ]
        return max(asking)[1] if asking else None

    def _noted_sudo(self, session: str, call: str, resources: tuple[str, ...]) -> None:
        if not any(_SUDO.search(resource) for resource in resources):
            return
        self._sudo_noted += 1
        self._sudo_calls[(session, call)] = self._sudo_noted

    def _reply(self, session: str, request: str, answer: Reply, message: str) -> None:
        """Answer a request; one the Engine cannot take is let go, so a single
        bad reply never ends the conversation."""
        # The logged Engine records a refused reply (Thoth ADR 0006).
        try:
            self._engine.reply(session, request, answer, message)
        except EngineError:
            with self._request_lock:
                self._failed_replies.setdefault(session, set()).add(request)

    def allow_waiting(self) -> list[Decision]:
        """Allow, once each, the actions waiting on a card: auto mode has just
        been turned on. One with no Osiris name stays with the person."""
        found = (
            self.answer(s, r, Answer.ONCE)
            for (s, r), asking in list(self._waiting.items())
            if asking.named
        )
        return [decision for decision in found if decision is not None]

    def answer(
        self, session: str, request: str, answer: Answer, reply: str = ""
    ) -> Decision | None:
        """Answer a card; a typed reply refuses the action and is passed to the
        model in its place. None when nothing is waiting under it."""
        asking = self._waiting.pop((session, request), None)
        if asking is None:
            return None
        allow = answer is not Answer.DENY and not reply
        if not allow:
            self._reply(session, request, Reply.REJECT, reply or REFUSED)
        else:
            always = answer is Answer.ALWAYS
            self._reply(session, request, Reply.ALWAYS if always else Reply.ONCE, "")
        if allow:
            return Allowed(session, asking.action, asking.resources, asking.call)
        reason = f"You replied: {reply}" if reply else DENIED
        return Refused(session, asking.action, asking.resources, asking.call, reason)

    def answer_form(
        self, session: str, form: str, answers: Mapping[str, FormAnswer]
    ) -> str | None:
        """The person's answer to what the model asked, passed to the Engine.
        Why the Engine would not take it, or None when it did."""
        try:
            self._engine.answer_form(session, form, answers)
        except EngineError as error:
            return str(error)
        except Exception:
            # Lost on its way: only the Engine knows whether it took it.
            with self._request_lock:
                self._failed_replies.setdefault(session, set()).add(form)
            raise
        return None

    def _called(self, event: ToolCalled) -> None:
        """A command is noted even if the Engine's rules ran it without
        asking, so its sudo finds its session."""
        if command := event.fields.command:
            self._noted_sudo(event.session, event.call, (command,))

    def _requested(self, requested: ToolRequested) -> Decision | None:
        """Answered by the policy in force; one held for the person waits for
        their card."""
        key = ("approval", requested.request)
        if not self._first_card(requested.session, key):
            return None
        try:
            decision = self._policy().request(requested)
        except Exception:
            with self._request_lock:
                self._seen_requests.get(requested.session, set()).discard(key)
            raise
        if isinstance(decision, Asking):
            self._waiting[(decision.session, decision.request)] = decision
        return decision

    def _first_card(self, session: str, key: tuple[str, str]) -> bool:
        with self._request_lock:
            seen = self._seen_requests.setdefault(session, set())
            if key in seen:
                return False
            seen.add(key)
            return True

    def allow_once(self, requested: ToolRequested) -> None:
        """Tell the Engine to run it once; a command is noted first, so its
        sudo finds its session as soon as it starts."""
        if requested.action == Action.COMMAND and requested.call:
            self._noted_sudo(requested.session, requested.call, requested.resources)
        self._reply(requested.session, requested.request, Reply.ONCE, "")

    def _ended(self, event: Event) -> None:
        """A session that ends is no longer running, unless it was cut in on:
        the Engine goes on with the message at once."""
        if not isinstance(event, Finished | Stopped | Failed):
            return
        with self._request_lock:
            self._seen_requests.pop(event.session, None)
            self._failed_replies.pop(event.session, None)
        for held in [key for key in self._waiting if key[0] == event.session]:
            del self._waiting[held]
        for call in [key for key in self._sudo_calls if key[0] == event.session]:
            del self._sudo_calls[call]
        cut_in = event.session in self._cutting_in
        self._cutting_in.discard(event.session)
        if not (cut_in and isinstance(event, Stopped)):
            self._running.discard(event.session)
        if self._restart_when_idle and not self._running:
            self._restart_when_idle = False
            self.restart_tools()

    def reply_failed(self, session: str, request: str) -> bool:
        with self._request_lock:
            return request in self._failed_replies.get(session, set())

    def restore_waiting(self, event: Event) -> Event | Decision | None:
        # A failed reply is not evidence that the Engine consumed the request.
        if isinstance(event, ToolRequested):
            self._forget_failed(event.session, event.request, "approval")
        elif isinstance(event, FormAsked):
            self._forget_failed(event.session, event.form, "form")
        return self.handle(event)

    def _forget_failed(self, session: str, request: str, kind: str) -> None:
        with self._request_lock:
            failed = self._failed_replies.get(session, set())
            if request in failed:
                failed.discard(request)
                self._seen_requests.get(session, set()).discard((kind, request))

    def handle(self, event: Event) -> Event | Decision | None:
        """Apply policy to what the Engine reports; the event is passed on.

        None for another program's session: the Engine's stream carries them all.
        """
        if event.session not in self._folders:
            return None
        self._ended(event)
        match event:
            case ToolCalled():
                self._called(event)
            case ToolFinished():
                self._sudo_calls.pop((event.session, event.call), None)
            case Delivered():
                self._running.add(event.session)
            case ToolRequested():
                return self._requested(event)
            case FormAsked() if not self._first_card(
                event.session, ("form", event.form)
            ):
                return None
        return event


def _drop[K, V](keyed: MutableMapping[K, V], owned: Callable[[K], bool]) -> None:
    for key in [key for key in list(keyed) if owned(key)]:
        keyed.pop(key, None)
