from threading import Lock
from typing import cast

from thoth.conversations import Conversation, HistoryRead
from thoth.programs import WentBack
from thoth.status import Status
from thoth.way_in.conversation import ConversationForm, decode_conversation
from thoth.way_in.conversations_view import ConversationsView
from thoth.way_in.history_read import (
    HistoryReadForm,
    decode_history_read,
    decode_history_statuses,
)
from thoth.way_in.kept_reads import KeptReads
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.socket_area import SocketArea

_STATUS_TTL = 0.5


class SocketHistory(SocketArea):
    def __init__(self, rpc: RpcClient, view: ConversationsView) -> None:
        super().__init__(rpc)
        self._view = view
        self._presence = Lock()
        self._shown: tuple[str | None, bool] = (None, False)
        self._kept = KeptReads[str, dict[str, Status]](_STATUS_TTL)

    def clear_cache(self) -> None:
        self._kept.clear()

    def load_history(self) -> HistoryRead:
        raw = cast(HistoryReadForm, self._raw("history.load_history"))
        self._kept.keep("statuses", decode_history_statuses(raw))
        return decode_history_read(raw)

    def history_statuses(self) -> dict[str, Status]:
        # Only a full history load keeps the statuses: this read is the
        # fallback for between loads, as it was before reads were kept.
        kept = self._kept.read(
            "statuses",
            lambda: (self._read_or("history.statuses", dict[str, Status]()), False),
        )
        return dict(kept)

    def conversation(self, session: str) -> Conversation | None:
        return self._view.get(session) or self._read(session)

    def refresh(self, session: str) -> Conversation | None:
        """Read the whole Conversation again, past the copy kept."""
        return self._read(session)

    def _read(self, session: str) -> Conversation | None:
        try:
            raw = self._raw("history.conversation", session, timeout=2)
        except OSError:
            return None
        return self._snapshot(raw) if raw is not None else None

    def open_past(self, session: str) -> Conversation:
        talk = self._snapshot(self._raw("history.open_past", session))
        if talk is None:
            raise ValueError("Conversation was deleted")
        return talk

    def _snapshot(self, raw: object) -> Conversation | None:
        talk, sequence = decode_conversation(cast(ConversationForm, raw))
        return self._view.snapshot(talk, sequence)[0]

    def archive(self, session: str) -> None:
        self._call("history.archive", session)

    def delete(self, session: str) -> None:
        self._call("history.delete", session)

    def create_project(self, name: str, folder: str) -> None:
        self._call("history.create_project", name, folder)

    def remove_project(self, folder: str) -> None:
        self._call("history.remove_project", folder)

    def go_back(self, session: str, message: str, questions: int) -> WentBack:
        result = cast(
            WentBack, self._call("conversation.go_back", session, message, questions)
        )
        if result.past is not None:
            self._read(session)
        return result

    def take_back(self, session: str, message: str) -> None:
        self._call("conversation.take_back", session, message)
        self._view.unqueue(session, message)

    def stop(self, session: str | None) -> None:
        self._call("conversation.stop", session)

    def show(self, session: str | None, *, visible: bool) -> bool:
        with self._presence:
            self._shown = (session, visible)
            return self._send_presence()

    def _send_presence(self) -> bool:
        try:
            return self._presence_call()
        except OSError:
            return False

    def _presence_call(self) -> bool:
        return cast(bool, self._call("screen.show", *self._shown, timeout=2))

    def resync(self) -> None:
        self._live_read()
        with self._presence:
            self._presence_call()

    def live(self) -> dict[str, Conversation]:
        try:
            return self._live_read()
        except OSError:
            return self._view.all()

    def _live_read(self) -> dict[str, Conversation]:
        raw = cast(dict[str, dict[str, object]], self._raw("screen.live", timeout=2))
        return {
            session: talk
            for session, encoded in raw["items"].items()
            if (talk := self._snapshot(encoded)) is not None
        }

    def unread(self) -> frozenset[str]:
        return self._read_or("screen.unread", frozenset())
