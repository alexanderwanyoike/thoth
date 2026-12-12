from collections.abc import Callable
from typing import cast

from thoth.conversations import Change, ConversationRefreshed
from thoth.engine import Text
from thoth.programs import ProgramChange
from thoth.way_in.change import ChangeForm, decode_change
from thoth.way_in.conversation import ConversationForm, decode_conversation
from thoth.way_in.conversations_view import ConversationsView
from thoth.way_in.engine_state import EngineState
from thoth.way_in.rpc_message import Message
from thoth.way_in.socket_asking import SocketAsking
from thoth.way_in.socket_engine import SocketEngine
from thoth.way_in.socket_programs import SocketPrograms
from thoth.way_in.wire_value import decode_value


class SocketEvents:
    def __init__(
        self,
        view: ConversationsView,
        asking: SocketAsking,
        engine: SocketEngine,
        programs: SocketPrograms,
        *,
        refetch: Callable[[str], None] = lambda _session: None,
    ) -> None:
        self._view = view
        self._refetch = refetch
        self._refetching: set[str] = set()
        self._asking = asking
        self._engine = engine
        self._programs = programs
        self._subscribers: list[Callable[[Change], None]] = []

    def subscribe(self, *subscribers: Callable[[Change], None]) -> None:
        self._subscribers.extend(subscribers)

    def receive(self, method: str, params: Message) -> None:
        match method:
            case "Asking":
                self._asking.changed(params)
            case "Snapshot":
                if (session := self._snapshot(params)) is not None:
                    self._publish(ConversationRefreshed(session))
            case "HistoryChanged":
                self._history_changed(params.get("session"))
            case "Removed" if isinstance(removed_session := params.get("session"), str):
                if type(
                    sequence := params.get("sequence")
                ) is int and self._view.forget(removed_session, sequence):
                    self._publish(
                        ConversationRefreshed(
                            removed_session, history=True, removed=True
                        )
                    )
            case "Changed":
                self._changed(params)
            case "ProgramChanged":
                self._programs.changed(
                    cast(ProgramChange, decode_value(params["value"]))
                )
            case "EngineChanged":
                self._engine.received(cast(EngineState, decode_value(params["value"])))

    def _history_changed(self, session: object) -> None:
        if isinstance(session, str):
            self._publish(ConversationRefreshed(session, history=True))
        elif session is None:
            # A Project changed, which names no Conversation: the window only
            # reads its history again.
            self._publish(ConversationRefreshed("", history=True))

    def _changed(self, params: Message) -> None:
        change, sequence = decode_change(cast(ChangeForm, params["change"]))
        if params["snapshot"] is not None:
            self._snapshot(params)
        elif isinstance(change, Text) and (
            self._view.follow_on(change, sequence) is None
        ):
            if change.session not in self._refetching:
                self._refetching.add(change.session)
                self._refetch(change.session)
            return
        self._publish(change)

    def _snapshot(self, params: Message) -> str | None:
        if params["snapshot"] is None:
            return None
        snapshot, sequence = decode_conversation(
            cast(ConversationForm, params["snapshot"])
        )
        _, accepted = self._view.snapshot(snapshot, sequence)
        return snapshot.session if accepted else None

    def refreshed(self, session: str) -> None:
        self._refetching.discard(session)
        self._publish(ConversationRefreshed(session))

    def _publish(self, change: Change) -> None:
        for subscriber in self._subscribers:
            subscriber(change)
