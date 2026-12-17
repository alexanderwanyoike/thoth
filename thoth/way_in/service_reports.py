import sys
from collections.abc import Callable
from typing import cast

from thoth.background import off_main_loop
from thoth.conversations import (
    AdminClosed,
    AdminOpened,
    AnswerRecorded,
    Change,
    Conversation,
    FormResolved,
    Turn,
)
from thoth.engine import (
    Answered,
    Delivered,
    EngineNotFound,
    Failed,
    Finished,
    FormAsked,
    Stopped,
    Text,
    ToolCalled,
    ToolFinished,
)
from thoth.glib_loop import on_main_loop
from thoth.permissions import Allowed, Asking, Refused
from thoth.programs import ProgramChange
from thoth.way_in.change import encode_change
from thoth.way_in.client import Client
from thoth.way_in.conversation import ConversationForm, encode_conversation
from thoth.way_in.engine_state import EngineState
from thoth.way_in.rpc_message import Message
from thoth.way_in.wire_value import encode_value

type ScopedEmit = Callable[[str, Message, frozenset[str] | None], None]


class ServiceReports:
    def __init__(
        self,
        client: Client,
        emit: ScopedEmit,
        following: Callable[[str], frozenset[str]],
    ) -> None:
        self._client = client
        self._emit = emit
        self._following = following
        self._sequence: dict[str, int] = {}
        # The turn itself, not its place: a question tried again takes the
        # place of the turn before, and its served count starts again at 0.
        self._served: dict[str, tuple[Turn | None, int]] = {}

    def _advance(self, session: str) -> int:
        sequence = self._sequence.get(session, 0) + 1
        self._sequence[session] = sequence
        return sequence

    def encode_talk(self, value: object) -> ConversationForm | None:
        if value is None:
            return None
        talk = cast(Conversation, value)
        return encode_conversation(talk, self._sequence.get(talk.session or "", 0))

    def encode_live(self, value: object) -> Message:
        talks = cast(dict[str, Conversation], value)
        return {
            "type": "map",
            "items": {
                session: self.encode_talk(talk) for session, talk in talks.items()
            },
        }

    def _snapshot(self, session: str) -> ConversationForm | None:
        return self.encode_talk(self._client.conversation(session))

    def show(self, screen: str, session: str, *, visible: bool = True) -> None:
        scope = frozenset({screen})
        snapshot = self._snapshot(session)
        if snapshot is None and self._client.engine.state().connected:
            # Loading reads it; a hidden Screen loads it once it is shown.
            if visible:
                self._load(session, scope)
            return
        self._sent(snapshot, scope)

    def _sent(self, snapshot: ConversationForm | None, scope: frozenset[str]) -> None:
        self._emit(
            "Snapshot",
            {"type": "conversation_snapshot", "snapshot": snapshot},
            scope,
        )

    def _load(self, session: str, scope: frozenset[str]) -> None:
        """Read a Conversation the service does not hold, off the main loop:
        only the running ones are live after a restart."""

        def failed(error: Exception) -> None:
            if isinstance(error, EngineNotFound):
                on_main_loop(lambda: self._removed(session, scope))
            else:
                print(f"Thoth: could not load {session}: {error}", file=sys.stderr)

        off_main_loop(
            lambda: self._client.open_past(session),
            lambda talk: self._sent(self.encode_talk(talk), scope),
            failed,
        )

    def refreshed(self, session: str) -> None:
        self._advance(session)
        if scope := self._following(session):
            self._emit(
                "Snapshot",
                {"type": "conversation_snapshot", "snapshot": self._snapshot(session)},
                scope,
            )
        self.history_changed(session)

    def _can_omit_snapshot(self, session: str, change: Change) -> bool:
        if isinstance(change, ToolFinished):
            return not self._note_served(session)
        return isinstance(
            change, Text | Answered | ToolCalled | Allowed | Refused | Delivered
        )

    def _note_served(self, session: str) -> bool:
        """Keep the latest turn's served count: True when it grew, as the
        Screen cannot add an Osiris tool step from a delta."""
        talk = self._client.conversation(session)
        turn = talk.turns[-1] if talk is not None and talk.turns else None
        served = (turn, turn.served if turn is not None else 0)
        last_turn, last_served = self._served.get(session, (turn, 0))
        if last_turn is turn and last_served == served[1]:
            return False
        self._served[session] = served
        return True

    def changed(self, change: Change) -> None:
        session = change.session
        sequence = self._advance(session)
        if scope := self._following(session):
            self._emit(
                "Changed",
                {
                    "type": "conversation_change",
                    "change": encode_change(change, sequence),
                    # Streamed words and routine tool/answer events apply as
                    # deltas on the Screen; a gap triggers a fresh snapshot.
                    "snapshot": None
                    if self._can_omit_snapshot(session, change)
                    else self._snapshot(session),
                },
                scope,
            )
        if isinstance(
            change,
            Asking
            | Allowed
            | Refused
            | FormAsked
            | FormResolved
            | AdminOpened
            | AdminClosed
            | AnswerRecorded
            | Finished
            | Stopped
            | Failed,
        ):
            self.history_changed(session)

    def removed(self, session: str) -> None:
        self._advance(session)
        self._removed(session, None)

    def _removed(self, session: str, scope: frozenset[str] | None) -> None:
        self._emit(
            "Removed",
            {
                "type": "conversation_removed",
                "session": session,
                "sequence": self._sequence.get(session, 0),
            },
            scope,
        )

    def history_changed(self, session: str | None = None) -> None:
        self._emit(
            "HistoryChanged", {"type": "history_changed", "session": session}, None
        )

    def program(self, change: ProgramChange) -> None:
        self._emit(
            "ProgramChanged",
            {"type": "program_changed", "value": encode_value(change)},
            None,
        )

    def engine(self, state: EngineState) -> None:
        self._emit(
            "EngineChanged",
            {"type": "engine_changed", "value": encode_value(state)},
            None,
        )
