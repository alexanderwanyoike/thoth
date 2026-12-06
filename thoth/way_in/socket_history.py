from typing import cast

from thoth.conversations import Conversation, HistoryRead
from thoth.programs import WentBack
from thoth.status import Status
from thoth.way_in.conversations_view import ConversationsView
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.socket_area import SocketArea


class SocketHistory(SocketArea):
    def __init__(self, rpc: RpcClient, view: ConversationsView) -> None:
        super().__init__(rpc)
        self._view = view

    def load_history(self) -> HistoryRead:
        return cast(HistoryRead, self._call("history.load_history"))

    def history_statuses(self) -> dict[str, Status]:
        return cast(dict[str, Status], self._call("history.statuses"))

    def conversation(self, session: str) -> Conversation | None:
        return self._view.get(session) or self._read(session)

    def _read(self, session: str) -> Conversation | None:
        talk = cast(Conversation | None, self._call("history.conversation", session))
        return self._view.keep(talk) if talk is not None else None

    def open_past(self, session: str) -> Conversation:
        return self._view.keep(
            cast(Conversation, self._call("history.open_past", session))
        )

    def archive(self, session: str) -> None:
        self._call("history.archive", session)

    def delete(self, session: str) -> None:
        self._call("history.delete", session)
        self._view.forget(session)

    def go_back(self, session: str, message: str, questions: int) -> WentBack:
        result = cast(
            WentBack, self._call("conversation.go_back", session, message, questions)
        )
        if result.past is not None:
            self._read(session)
        return result

    def take_back(self, session: str, message: str) -> None:
        self._call("conversation.take_back", session, message)
        if (talk := self._view.get(session)) is not None:
            talk.unqueued(message)

    def stop(self, session: str | None) -> None:
        self._call("conversation.stop", session)

    def show(self, session: str | None, *, visible: bool) -> bool:
        return cast(bool, self._call("screen.show", session, visible))

    def live(self) -> dict[str, Conversation]:
        talks = cast(dict[str, Conversation], self._call("screen.live"))
        return {session: self._view.keep(talk) for session, talk in talks.items()}

    def unread(self) -> frozenset[str]:
        return cast(frozenset[str], self._call("screen.unread"))
