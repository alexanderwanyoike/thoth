import traceback
from collections.abc import Callable
from pathlib import Path
from threading import Thread

from thoth.conversations import AskingChange, Change, Conversation, HistoryRead, Turn
from thoth.engine import Question
from thoth.programs import WentBack
from thoth.status import Status
from thoth.way_in.conversations_view import ConversationsView
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.socket_accounts import SocketAccounts
from thoth.way_in.socket_asking import SocketAsking
from thoth.way_in.socket_attachments import SocketAttachments
from thoth.way_in.socket_auto_mode import SocketAutoMode
from thoth.way_in.socket_cards import SocketCards
from thoth.way_in.socket_connectors import SocketConnectors
from thoth.way_in.socket_embeds import SocketEmbeds
from thoth.way_in.socket_engine import SocketEngine
from thoth.way_in.socket_events import SocketEvents
from thoth.way_in.socket_history import SocketHistory
from thoth.way_in.socket_programs import SocketPrograms
from thoth.way_in.socket_rules import SocketRules
from thoth.way_in.socket_skills import SocketSkills
from thoth.way_in.socket_workspace import SocketWorkspace


class SocketClient:
    def __init__(
        self,
        path: Path,
        deliver: Callable[[Callable[[], None]], None],
        *,
        reconnect: bool = False,
        home: Path,
    ) -> None:
        self._rpc = rpc = RpcClient(
            path,
            lambda method, params: self._events.receive(method, params),
            deliver=deliver,
        )
        view = ConversationsView(deliver)
        self._asking = SocketAsking(rpc, view)
        self._history = SocketHistory(rpc, view)
        self.cards = SocketCards(rpc)
        self.accounts = SocketAccounts(rpc)
        self.workspace = SocketWorkspace(rpc, home)
        self.programs = SocketPrograms(rpc)
        self.programs.subscribe(lambda _c: self.workspace.clear_cache())
        self.skills = SocketSkills(rpc)
        self.connectors = SocketConnectors(rpc)
        self.rules = SocketRules(rpc)
        self.auto_mode = SocketAutoMode(rpc)
        self.attachments = SocketAttachments(rpc)
        self.embeds = SocketEmbeds(rpc)

        def before_connect() -> None:
            view.reset_sequences()
            self._history.clear_cache()
            self.accounts.clear_cache()
            self.auto_mode.clear_cache()
            self.programs.clear_cache()
            self.workspace.clear_cache()

        self.engine = SocketEngine(
            rpc,
            deliver,
            reconnect=reconnect,
            on_ready=self._history.resync,
            before_connect=before_connect,
        )
        self.screen = self._history
        self._deliver = deliver
        self._events = SocketEvents(
            view, self._asking, self.engine, self.programs, refetch=self._refetch
        )

    def _refetch(self, session: str) -> None:
        """After a gap in the streamed words, off the loop that delivered them."""

        def read() -> None:
            try:
                self._history.refresh(session)
            # The next gap reads it again; say why this one failed.
            except Exception:
                traceback.print_exc()
            finally:
                self._deliver(lambda: self._events.refreshed(session))

        Thread(target=read, daemon=True).start()

    def ask(self, conversation: Conversation, turn: Turn, question: Question) -> None:
        self._asking.ask(conversation, turn, question)

    def queue(self, conversation: Conversation, question: Question) -> None:
        self._asking.queue(conversation, question)

    def send_now(self, conversation: Conversation, question: Question) -> None:
        self._asking.send_now(conversation, question)

    def take_back(self, session: str, message: str) -> None:
        self._history.take_back(session, message)

    def stop(self, session: str | None) -> None:
        self._history.stop(session)

    def load_history(self) -> HistoryRead:
        return self._history.load_history()

    def history_statuses(self) -> dict[str, Status]:
        return self._history.history_statuses()

    def conversation(self, session: str) -> Conversation | None:
        return self._history.conversation(session)

    def open_past(self, session: str) -> Conversation:
        return self._history.open_past(session)

    def archive(self, session: str) -> None:
        self._history.archive(session)

    def delete(self, session: str) -> None:
        self._history.delete(session)

    def create_project(self, name: str, folder: str) -> None:
        self._history.create_project(name, folder)

    def remove_project(self, folder: str) -> None:
        self._history.remove_project(folder)

    def go_back(self, session: str, message: str, questions: int) -> WentBack:
        return self._history.go_back(session, message, questions)

    def subscribe_changes(self, *subscribers: Callable[[Change], None]) -> None:
        self._events.subscribe(*subscribers)

    def subscribe_asking(self, *subscribers: Callable[[AskingChange], None]) -> None:
        self._asking.subscribe(*subscribers)

    def close(self) -> None:
        self.engine.close()
