from collections.abc import Iterator, Mapping
from pathlib import Path

from thoth.conversations.ports import Logs
from thoth.engine import (
    Engine,
    Event,
    FormAnswer,
    ModelRef,
    Past,
    PastTurn,
    Reply,
    Revert,
)
from thoth.picker import Reference


class LoggedEngine:
    """Any Engine, with what Thoth sends it and hears from it written to the
    Thoth log. ``ours`` is the sessions Thoth works in, shared by the logged
    Engine of each connect, as a reconnect keeps them running."""

    def __init__(self, engine: Engine, log: Logs, ours: set[str]) -> None:
        self._engine = engine
        self._log = log
        self._ours = ours

    def start(
        self, model: ModelRef | None = None, directory: Path | None = None
    ) -> str:
        return self._engine.start(model, directory)

    def send(
        self, session: str, text: str, references: tuple[Reference, ...] = ()
    ) -> str:
        self._log.write("sent", session=session, text=text)
        return self._engine.send(session, text, references)

    def withdraw(self, session: str, message: str) -> None:
        self._engine.withdraw(session, message)

    def events(self) -> Iterator[Event]:
        return self._engine.events()

    def reply(self, session: str, request: str, answer: Reply, message: str) -> None:
        self._engine.reply(session, request, answer, message)

    def answer_form(
        self, session: str, form: str, answers: Mapping[str, FormAnswer]
    ) -> None:
        self._engine.answer_form(session, form, answers)

    def revert(self, session: str, message: str) -> Revert:
        return self._engine.revert(session, message)

    def keep_revert(self, session: str) -> None:
        self._engine.keep_revert(session)

    def cancel_revert(self, session: str) -> None:
        self._engine.cancel_revert(session)

    def stop(self, session: str) -> None:
        self._engine.stop(session)

    def cut_in(self, session: str) -> None:
        self._engine.cut_in(session)

    def switch_model(self, session: str, model: ModelRef) -> None:
        self._engine.switch_model(session, model)

    def rename(self, session: str, title: str) -> None:
        self._engine.rename(session, title)

    def archive(self, session: str) -> None:
        self._engine.archive(session)

    def delete(self, session: str) -> None:
        self._engine.delete(session)

    def where(self, session: str) -> Path:
        return self._engine.where(session)

    def move(self, session: str, directory: Path) -> None:
        self._engine.move(session, directory)

    def conversations(self) -> list[Past]:
        return self._engine.conversations()

    def history(self, session: str) -> list[PastTurn]:
        return self._engine.history(session)

    def attach_tools(self, name: str, command: list[str], directory: Path) -> None:
        self._engine.attach_tools(name, command, directory)

    def has_tools(self, name: str, directory: Path) -> bool:
        return self._engine.has_tools(name, directory)

    def action(self, server: str, tool: str) -> str:
        return self._engine.action(server, tool)
