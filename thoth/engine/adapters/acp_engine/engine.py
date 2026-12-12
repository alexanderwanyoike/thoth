"""The ACP Engine."""

from __future__ import annotations

import asyncio
import queue
import threading
import uuid
from collections.abc import Callable, Coroutine, Iterator, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol, cast

from acp import PROTOCOL_VERSION, Client, connect_to_agent
from acp.connection import StreamEvent
from acp.schema import (
    ClientCapabilities,
    ElicitationCapabilities,
    ElicitationFormCapabilities,
    TextContentBlock,
)
from osiris.platform import ChildProcess, ChildProcesses

from thoth.context import ContextUse
from thoth.engine import (
    Delivered,
    EngineError,
    Event,
    Failed,
    Finished,
    FormAnswer,
    ModelRef,
    Past,
    Reply,
    Stopped,
)
from thoth.engine.adapters.acp_engine.agent_cli import AgentCli
from thoth.engine.adapters.acp_engine.loop_thread import LoopThread
from thoth.engine.adapters.acp_engine.pipes import streams
from thoth.engine.adapters.acp_engine.running_agent import RunningAgent
from thoth.engine.adapters.acp_engine.thoth_client import ThothClient
from thoth.engine.adapters.acp_engine.updates import UpdateReader
from thoth.picker import Reference

#: The steering call of ACP's steering extension, without its leading "_".
_STEERING = "session/steering"

#: How long the Agent CLI has to start and open ACP.
_OPEN_SECONDS = 30
#: How long it has to answer a call; the Harness's own calls wait as long.
_CALL_SECONDS = 30
#: What Thoth can do for the agent: show forms, which its questions need.
_CAPABILITIES = ClientCapabilities(
    elicitation=ElicitationCapabilities(form=ElicitationFormCapabilities())
)


#: Each answer, as the kind of option ACP chooses.
_KINDS = {
    Reply.ONCE: "allow_once",
    Reply.ALWAYS: "allow_always",
    Reply.REJECT: "reject_once",
}


class Log(Protocol):
    """The Thoth log, where each message to and from the Agent CLI goes."""

    def write(self, kind: str, **fields: object) -> None: ...


class AcpEngine:
    def __init__(
        self,
        name: str,
        loop: LoopThread,
        agent: RunningAgent,
        events: queue.Queue[Event | None],
        steers: bool = False,
    ) -> None:
        self._name = name
        #: Whether the agent takes a message into the answer under way.
        self._steers = steers
        self._loop = loop
        self._agent = agent
        self._connection = agent.connection
        #: None ends events().
        self._events = events
        #: The answers under way; used on the loop thread only.
        self._answers: set[asyncio.Task[None]] = set()
        #: The sessions answering now; loop only.
        self._answering: set[str] = set()
        #: The messages that wait for each session's answer to end, held by
        #: Thoth so each can still be taken back; loop only.
        self._held: dict[str, list[tuple[str, str]]] = {}
        #: The sessions whose answer Send now stops, to send what waits.
        self._cut: set[str] = set()
        #: The sessions with a steering call under way, and how each answer
        #: that ended meanwhile ended: what waits is sent once the call is done.
        self._steering: set[str] = set()
        self._ended_while_steering: dict[str, Event] = {}
        self._watching = loop.call(self._watched())
        #: Taken by the first close and never given back.
        self._closing = threading.Lock()

    def start(
        self, model: ModelRef | None = None, directory: Path | None = None
    ) -> str:
        del model  # Each Conversation's model is set by a later card.
        opened = self._ask(
            self._connection.new_session(cwd=str(directory or Path.cwd()))
        )
        return opened.session_id

    def send(
        self, session: str, text: str, references: tuple[Reference, ...] = ()
    ) -> str:
        del references  # Sent as ACP resource links by a later card.
        message = uuid.uuid4().hex
        self._ask(self._sent(session, message, text))
        return message

    async def _sent(self, session: str, message: str, text: str) -> None:
        if self._agent.ended.is_set():
            raise ConnectionError(f"{self._name} has stopped")
        if session in self._answering:
            self._held.setdefault(session, []).append((message, text))
        else:
            self._answering.add(session)
            self._begin(session, [text])

    def _begin(self, session: str, texts: list[str]) -> None:
        """Start an answer to one message or more, counted at once, so the
        end of the events waits for it."""
        answering = asyncio.create_task(self._answered(session, texts))
        self._answers.add(answering)
        answering.add_done_callback(self._answers.discard)

    async def _answered(self, session: str, texts: list[str]) -> None:
        ended = await self._ended(session, texts)
        self._events.put(ended)
        self._next(session, ended)

    async def _ended(self, session: str, texts: list[str]) -> Event:
        """How the answer ended; any error ends it, and none is lost."""
        for text in texts:
            self._agent.client.asked(session, text)
        try:
            answered = await self._connection.prompt(
                session_id=session,
                prompt=[TextContentBlock(type="text", text=text) for text in texts],
            )
        except Exception as error:  # Each is the agent's reason, shown as it is.
            # Cut off by close, it was ended by Thoth, not failed by the agent.
            closed = self._closing.locked()
            return Stopped(session) if closed else Failed(session, str(error))
        if answered.stop_reason == "cancelled":
            return Stopped(session)
        return Finished(session)

    def _next(self, session: str, ended: Event) -> None:
        """Once an answer ends, the first message that waited for it is sent,
        or all of them after Send now's stop; after a stop the person made,
        none is: the window takes them back."""
        if session in self._steering:
            self._ended_while_steering[session] = ended
            return
        cut = session in self._cut
        self._cut.discard(session)
        held = self._held.get(session, [])
        if not held or (isinstance(ended, Stopped) and not cut):
            self._answering.discard(session)
            return
        sent = held[:] if cut else held[:1]
        del held[: len(sent)]
        if not held:
            del self._held[session]
        for message, _ in sent:
            self._events.put(Delivered(session, message))
        self._begin(session, [text for _, text in sent])

    def withdraw(self, session: str, message: str) -> None:
        self._ask(self._withdrawn(session, message))

    async def _withdrawn(self, session: str, message: str) -> None:
        held = self._held.get(session, [])
        waiting = next((each for each in held if each[0] == message), None)
        if waiting is None:
            raise LookupError(f"message {message} no longer waits in {session}")
        held.remove(waiting)
        if not held:
            del self._held[session]

    def reply(self, session: str, request: str, answer: Reply, message: str) -> None:
        del message  # ACP passes no message with an answer.
        self._ask(self._agent.client.answer(session, request, _KINDS[answer]))

    def answer_form(
        self, session: str, form: str, answers: Mapping[str, FormAnswer]
    ) -> None:
        self._ask(self._agent.client.answer_form(session, form, answers))

    def stop(self, session: str) -> None:
        self._ask(self._stopped(session))

    async def _stopped(self, session: str) -> None:
        """Ask the agent to end the turn; its answer to the prompt then says
        it was cancelled. ACP has the client answer what waits as cancelled."""
        await self._connection.cancel(session_id=session)
        await self._agent.client.cancel(session)

    def cut_in(self, session: str) -> bool:
        return self._ask(self._cut_in(session))

    async def _cut_in(self, session: str) -> bool:
        """What waits goes into the answer under way, if the agent can take
        it; if not, the answer stops, and what waits is then sent. With
        nothing waiting, the message is already answering on its own."""
        if not self._held.get(session):
            return False
        if self._steers:
            await self._steered(session)
            return False
        self._cut.add(session)
        await self._stopped(session)
        return True

    async def _steered(self, session: str) -> None:
        """Each message that waits, in turn, until the agent hands one back
        because the answer has ended; that one and the rest then wait for
        the answer's end, as any message does. A message leaves the queue
        only once the agent has taken it in."""
        self._steering.add(session)
        try:
            while held := self._held.get(session):
                message, text = held[0]
                if not await self._steer(session, text):
                    return
                if (held := self._held.get(session)) and held[0][0] == message:
                    del held[0]
                    if not held:
                        del self._held[session]
                self._events.put(Delivered(session, message))
        finally:
            self._steering.discard(session)
            if (ended := self._ended_while_steering.pop(session, None)) is not None:
                self._next(session, ended)

    async def _steer(self, session: str, text: str) -> bool:
        """Whether the agent took the text into the answer under way."""
        steered = await self._connection.ext_method(
            _STEERING,
            {
                "sessionId": session,
                "prompt": [{"type": "text", "text": text}],
                "_meta": {"steering": {"idleBehavior": "promptRequired"}},
            },
        )
        return steered.get("outcome") == "injected"

    def context_use(self, session: str) -> ContextUse:
        return self._ask(self._agent.client.context_use(session))

    def conversations(self) -> list[Past]:
        listed = self._ask(self._connection.list_sessions())
        pasts = [
            Past(
                session.session_id,
                session.title or "",
                Path(session.cwd),
                _seconds(session.updated_at),
                self._name,
            )
            for session in listed.sessions
        ]
        return sorted(pasts, key=lambda past: past.updated, reverse=True)

    def _ask[T](self, work: Coroutine[Any, Any, T]) -> T:
        """Run a call on the loop; what the agent or the pipe fails with is
        an Engine error, which the Harness catches."""
        try:
            return self._loop.call(work, _CALL_SECONDS)
        except TimeoutError as error:
            raise EngineError(
                f"{self._name} did not answer in {_CALL_SECONDS} seconds"
            ) from error
        except Exception as error:  # Each is the agent's reason, shown as it is.
            raise EngineError(str(error)) from error

    def events(self, on_ready: Callable[[], None] | None = None) -> Iterator[Event]:
        """``on_ready`` is called at once: ``connect`` already opened ACP."""
        if on_ready is not None:
            on_ready()
        while (event := self._events.get()) is not None:
            yield event

    async def _watched(self) -> asyncio.Task[None]:
        return asyncio.create_task(self._watch())

    async def _watch(self) -> None:
        """Once the agent's output closes, the library fails each answer under
        way; when they have all ended, so do the events."""
        await self._agent.ended.wait()
        while self._answers:
            await asyncio.gather(*self._answers)
        self._events.put(None)

    def close(self) -> None:
        if not self._closing.acquire(blocking=False):
            return
        try:
            self._loop.call(self._closed())
        finally:
            self._loop.stop()
            if self._agent.child.running:
                self._agent.child.stop()
            # The watch may have been cancelled with the loop; a second end
            # after its own is never read.
            self._events.put(None)

    async def _closed(self) -> None:
        await self._agent.end()
        await self._watching


def connect(cli: AgentCli, children: ChildProcesses, log: Log) -> AcpEngine:
    """Start the Agent CLI and open ACP with it. The process starts on the
    loop thread, which lives as long as the Engine: the process port ends it
    when the thread that started it ends."""
    loop = LoopThread()
    started: list[ChildProcess] = []
    events: queue.Queue[Event | None] = queue.Queue()

    def observe(event: StreamEvent) -> None:
        params = event.message.get("params")
        session = params.get("sessionId") if isinstance(params, dict) else None
        log.write(
            "acp",
            direction=event.direction.value,
            message=event.message,
            **({"session": session} if session else {}),
        )

    client = ThothClient(events, UpdateReader(cli.names, cli.plan_limits))

    async def opened() -> RunningAgent:
        child = children.start(*cli.command)
        started.append(child)
        pipes = await streams(child)
        connection = connect_to_agent(
            cast(Client, client),
            pipes.writer,
            pipes.reader,
            observers=[observe],
            # Questions to the person (elicitation) are still unstable in ACP.
            use_unstable_protocol=True,
        )
        return RunningAgent(child, connection, client, pipes)

    try:
        agent = loop.call(opened())
    except Exception as error:  # Whatever kept it from starting, nothing is left.
        loop.stop()
        for child in started:
            child.stop()
        raise EngineError(f"{cli.name} did not start: {error}") from error
    try:
        opening = loop.call(
            agent.connection.initialize(
                protocol_version=PROTOCOL_VERSION, client_capabilities=_CAPABILITIES
            ),
            _OPEN_SECONDS,
        )
    except Exception as error:  # Whatever kept ACP from opening, nothing is left.
        _abandoned(loop, agent)
        raise _not_opened(cli.name, error) from error
    meta = opening.field_meta or {}
    steering = meta.get("steering") or {}
    return AcpEngine(cli.name, loop, agent, events, bool(steering.get("supported")))


def _abandoned(loop: LoopThread, agent: RunningAgent) -> None:
    """Ended in the agent's own order, on the loop, then the loop too."""
    try:
        loop.call(agent.end())
    finally:
        loop.stop()


def _not_opened(name: str, error: Exception) -> EngineError:
    if isinstance(error, TimeoutError):
        return EngineError(f"{name} did not open ACP in {_OPEN_SECONDS} seconds")
    return EngineError(f"{name} did not start: {error}")


def _seconds(updated: str | None) -> float:
    """An ACP time, which is ISO 8601, in seconds since the epoch."""
    return datetime.fromisoformat(updated).timestamp() if updated else 0.0
