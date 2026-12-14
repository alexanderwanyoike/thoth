from collections.abc import Callable, Iterator, Mapping
from pathlib import Path

from thoth.bootstrap.not_connected.error import EngineNotConnected
from thoth.connectors import State
from thoth.context import ContextUse
from thoth.engine import (
    Attachment,
    Event,
    FormAnswer,
    FormAsked,
    ModelRef,
    Past,
    PastTurn,
    Question,
    Reply,
    Revert,
    ToolRequested,
)
from thoth.picker import Entry
from thoth.saved_rules import SavedRule
from thoth.skill_rules import SkillInfo


class NotConnectedEngine:
    """Lists nothing and changes nothing; what needs a running service is
    refused. The Harness holds questions until the real Engine connects, so
    it never starts a session here."""

    def start(
        self, model: ModelRef | None = None, directory: Path | None = None
    ) -> str:
        raise EngineNotConnected

    def send(self, session: str, question: Question) -> str:
        raise EngineNotConnected

    def refusal(
        self,
        attachments: tuple[Attachment, ...],
        session: str | None,
        model: ModelRef | None,
        folder: Path,
    ) -> str | None:
        raise EngineNotConnected

    def as_stills(self, attachment: Attachment) -> bool:
        raise EngineNotConnected

    def events(self, on_ready: Callable[[], None] | None = None) -> Iterator[Event]:
        raise EngineNotConnected

    def revert(self, session: str, message: str) -> Revert:
        raise EngineNotConnected

    def where(self, session: str) -> Path:
        raise EngineNotConnected

    def action(self, server: str, tool: str) -> str:
        raise EngineNotConnected

    def context_use(self, session: str) -> ContextUse:
        raise EngineNotConnected

    def withdraw(self, session: str, message: str) -> None:
        pass

    def reply(self, session: str, request: str, answer: Reply, message: str) -> None:
        pass

    def answer_form(
        self, session: str, form: str, answers: Mapping[str, FormAnswer]
    ) -> None:
        pass

    def keep_revert(self, session: str) -> None:
        pass

    def cancel_revert(self, session: str) -> None:
        pass

    def stop(self, session: str) -> None:
        pass

    def cut_in(self, session: str) -> None:
        pass

    def switch_model(self, session: str, model: ModelRef) -> None:
        pass

    def rename(self, session: str, title: str) -> None:
        pass

    def archive(self, session: str) -> None:
        pass

    def delete(self, session: str) -> None:
        pass

    def move(self, session: str, directory: Path) -> None:
        pass

    def attach_tools(self, name: str, command: list[str], directory: Path) -> None:
        pass

    def has_tools(self, name: str, directory: Path) -> bool:
        return False

    def active_sessions(self) -> frozenset[str]:
        return frozenset()

    def conversations(self) -> list[Past]:
        return []

    def history(self, session: str) -> list[PastTurn]:
        return []

    def skills(self, directory: Path) -> list[Entry]:
        return []

    def skill_details(self, directory: Path) -> list[SkillInfo]:
        return []

    def connector_states(self, directory: Path) -> dict[str, State]:
        return {}

    def resources(self, directory: Path) -> list[Entry]:
        return []

    def saved_rules(self) -> list[SavedRule]:
        return []

    def remove_saved_rule(self, rule: str) -> None:
        pass

    def waiting(self, session: str) -> list[ToolRequested | FormAsked]:
        return []
