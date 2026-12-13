from collections.abc import Callable, Iterator, Mapping
from dataclasses import asdict
from pathlib import Path

from osiris.platform import HttpError

from thoth.conversations.ports import Logs
from thoth.engine import (
    Answered,
    Attachment,
    Engine,
    Event,
    Failed,
    FormAnswer,
    ModelRef,
    Past,
    PastTurn,
    Question,
    Reply,
    Revert,
    Stopped,
    ToolCalled,
)


class LoggedEngine:
    """Any Engine, with what Thoth sends it and hears from it written to the
    Thoth log. ``ours`` is the sessions Thoth works in, shared by the logged
    Engine of each connect, as a reconnect keeps them running. It is written
    from the asking threads and read on the Engine's, with single adds,
    discards and lookups only, so the set needs no lock. An event checked
    just before a delete may still be written just after the log forgets
    the session; that window is one log write wide. While the Engine is asked
    to delete a session, its events are not logged, even if it refuses."""

    def __init__(self, engine: Engine, log: Logs, ours: set[str]) -> None:
        self._engine = engine
        self._log = log
        self._ours = ours

    def start(
        self, model: ModelRef | None = None, directory: Path | None = None
    ) -> str:
        return self._engine.start(model, directory)

    def send(self, session: str, question: Question) -> str:
        self._ours.add(session)
        self._log.write("sent", session=session, text=question.text)
        return self._engine.send(session, question)

    def refusal(
        self,
        attachments: tuple[Attachment, ...],
        session: str | None,
        model: ModelRef | None,
        folder: Path,
    ) -> str | None:
        return self._engine.refusal(attachments, session, model, folder)

    def as_stills(self, attachment: Attachment) -> bool:
        return self._engine.as_stills(attachment)

    def withdraw(self, session: str, message: str) -> None:
        self._engine.withdraw(session, message)
        self._log.write("withdrawn", session=session, message=message)

    def events(self, on_ready: Callable[[], None] | None = None) -> Iterator[Event]:
        for event in self._engine.events(on_ready):
            if event.session in self._ours:
                self._logged(event)
            yield event

    def _logged(self, event: Event) -> None:
        match event:
            case Answered(session, model, tokens, cost):
                self._log.write(
                    "answered",
                    session=session,
                    provider=model.provider,
                    model=model.model,
                    tokens=asdict(tokens),
                    cost=cost,
                )
            case ToolCalled(session, call, given, executed):
                self._log.write(
                    "tool", session=session, call=call, input=given, executed=executed
                )
            case Failed(session, message):
                self._log.write("failed", session=session, message=message)
            case Stopped(session):
                self._log.write("stopped", session=session)

    def reply(self, session: str, request: str, answer: Reply, message: str) -> None:
        try:
            self._engine.reply(session, request, answer, message)
        except HttpError as error:
            self._log.write(
                "reply-failed", session=session, request=request, error=str(error)
            )
            raise

    def answer_form(
        self, session: str, form: str, answers: Mapping[str, FormAnswer]
    ) -> None:
        try:
            self._engine.answer_form(session, form, answers)
        except HttpError as error:
            self._log.write(
                "form-answer-failed", session=session, form=form, error=str(error)
            )
            raise
        self._log.write(
            "form-answered", session=session, form=form, answers=dict(answers)
        )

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
        self._log.write("cut-in", session=session)

    def switch_model(self, session: str, model: ModelRef) -> None:
        self._engine.switch_model(session, model)

    def rename(self, session: str, title: str) -> None:
        self._engine.rename(session, title)

    def archive(self, session: str) -> None:
        self._engine.archive(session)

    def delete(self, session: str) -> None:
        mine = session in self._ours
        self._ours.discard(session)
        try:
            self._engine.delete(session)
        except BaseException:
            if mine:
                self._ours.add(session)
            raise
        self._log.forget(session)

    def where(self, session: str) -> Path:
        return self._engine.where(session)

    def move(self, session: str, directory: Path) -> None:
        self._engine.move(session, directory)

    def active_sessions(self) -> frozenset[str]:
        return self._engine.active_sessions()

    def conversations(self) -> list[Past]:
        return self._engine.conversations()

    def history(self, session: str) -> list[PastTurn]:
        self._ours.add(session)
        return self._engine.history(session)

    def attach_tools(self, name: str, command: list[str], directory: Path) -> None:
        self._engine.attach_tools(name, command, directory)

    def has_tools(self, name: str, directory: Path) -> bool:
        return self._engine.has_tools(name, directory)

    def action(self, server: str, tool: str) -> str:
        return self._engine.action(server, tool)
