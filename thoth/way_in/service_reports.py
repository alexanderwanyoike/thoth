from collections.abc import Callable

from thoth.conversations import Change
from thoth.programs import ProgramChange
from thoth.way_in.change import encode_change
from thoth.way_in.client import Client
from thoth.way_in.conversation import encode_conversation
from thoth.way_in.engine_state import EngineState
from thoth.way_in.rpc_message import Message
from thoth.way_in.wire_value import encode_value


class ServiceReports:
    def __init__(self, client: Client, emit: Callable[[str, Message], None]) -> None:
        self._client = client
        self._emit = emit
        self._sequence: dict[str, int] = {}

    def changed(self, change: Change) -> None:
        session = change.session
        sequence = self._sequence.get(session, 0) + 1
        self._sequence[session] = sequence
        talk = self._client.conversation(session)
        self._emit(
            "Changed",
            {
                "type": "conversation_change",
                "change": encode_change(change, sequence),
                "snapshot": encode_conversation(talk, sequence)
                if talk is not None
                else None,
            },
        )

    def program(self, change: ProgramChange) -> None:
        self._emit(
            "ProgramChanged", {"type": "program_changed", "value": encode_value(change)}
        )

    def engine(self, state: EngineState) -> None:
        self._emit(
            "EngineChanged", {"type": "engine_changed", "value": encode_value(state)}
        )
