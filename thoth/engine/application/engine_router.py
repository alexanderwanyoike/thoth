"""The Engine router: each Conversation's calls go to the Engine it is on."""

import traceback
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Protocol

from thoth.engine import (
    OPENCODE,
    Abilities,
    Engine,
    EngineError,
    FormAnswer,
    ModelRef,
    Past,
    PastTurn,
    Reply,
    Revert,
    asked_by_a_person,
)
from thoth.picker import Reference

PLAN_REFUSED = "A plan answers only a person's question"

#: Frames that pass a call on; what tried to call is the first frame past them.
_PASSING_ON = ("engine_router.py", "harness.py", "logged_engine.py", "contextlib.py")


class Refusals(Protocol):
    """Where a refused call is written: the Thoth log."""

    def __call__(self, *, call: str, engine: str, caller: str) -> None: ...


def _caller() -> str:
    for frame in reversed(traceback.extract_stack()[:-2]):
        name = Path(frame.filename).name
        if name not in _PASSING_ON:
            return f"{name}:{frame.name}"
    return "unknown"


class EngineRouter:
    """The calls of every connected Engine as one, so the Harness need not
    know how many there are."""

    def __init__(self, refused: Refusals, default: str = OPENCODE) -> None:
        self._engines: dict[str, Engine] = {}
        #: The Engines that run on a person's plan.
        self._plans: set[str] = set()
        self._refused = refused
        #: Which Engine holds each Conversation it has seen.
        self._owners: dict[str, str] = {}
        self._default = default

    def use(self, name: str, engine: Engine, *, plan: bool = False) -> None:
        """The Engine ``name`` connected, or connected again; ``plan`` when
        it runs on a person's plan, which answers only a person."""
        self._engines[name] = engine
        if plan:
            self._plans.add(name)

    def _for_a_person(self, call: str, name: str) -> None:
        if name in self._plans and not asked_by_a_person():
            try:
                self._refused(call=call, engine=name, caller=_caller())
            finally:
                raise EngineError(PLAN_REFUSED)

    def engine_of(self, session: str) -> str:
        """The Engine a Conversation is on; one not seen is on the default,
        as every Conversation from before was."""
        return self._owners.get(session, self._default)

    def _named(self, name: str) -> Engine:
        engine = self._engines.get(name)
        if engine is None:
            raise EngineError(f"The {name} Engine is not connected")
        return engine

    def _of(self, session: str) -> Engine:
        return self._named(self.engine_of(session))

    def abilities_of(self, session: str) -> Abilities:
        return self._of(session).abilities()

    def start(
        self, model: ModelRef | None = None, directory: Path | None = None
    ) -> str:
        name = model.engine if model is not None else self._default
        self._for_a_person("start", name)
        session = self._named(name).start(model, directory)
        self._owners[session] = name
        return session

    def send(
        self, session: str, text: str, references: tuple[Reference, ...] = ()
    ) -> str:
        self._for_a_person("send", self.engine_of(session))
        return self._of(session).send(session, text, references)

    def withdraw(self, session: str, message: str) -> None:
        self._of(session).withdraw(session, message)

    def reply(self, session: str, request: str, answer: Reply, message: str) -> None:
        self._of(session).reply(session, request, answer, message)

    def answer_form(
        self, session: str, form: str, answers: Mapping[str, FormAnswer]
    ) -> None:
        self._of(session).answer_form(session, form, answers)

    def revert(self, session: str, message: str) -> Revert:
        return self._of(session).revert(session, message)

    def keep_revert(self, session: str) -> None:
        self._of(session).keep_revert(session)

    def cancel_revert(self, session: str) -> None:
        self._of(session).cancel_revert(session)

    def stop(self, session: str) -> None:
        self._of(session).stop(session)

    def cut_in(self, session: str) -> bool:
        return self._of(session).cut_in(session)

    def switch_model(self, session: str, model: ModelRef) -> None:
        self._of(session).switch_model(session, model)

    def rename(self, session: str, title: str) -> None:
        self._of(session).rename(session, title)

    def archive(self, session: str) -> None:
        self._of(session).archive(session)

    def delete(self, session: str) -> None:
        self._of(session).delete(session)

    def where(self, session: str) -> Path:
        return self._of(session).where(session)

    def move(self, session: str, directory: Path) -> None:
        self._of(session).move(session, directory)

    def history(self, session: str) -> list[PastTurn]:
        return self._of(session).history(session)

    def active_sessions(self) -> frozenset[str]:
        found: set[str] = set()
        for name, engine in list(self._engines.items()):
            sessions = engine.active_sessions()
            self._owners.update(dict.fromkeys(sessions, name))
            found |= sessions
        return frozenset(found)

    def conversations(self) -> list[Past]:
        """Every Engine's Conversations, newest first, each naming its Engine."""
        found: list[Past] = []
        for name, engine in list(self._engines.items()):
            for past in engine.conversations():
                self._owners[past.session] = name
                found.append(replace(past, engine=name))
        return sorted(found, key=lambda past: past.updated, reverse=True)

    def attach_tools(self, name: str, command: list[str], directory: Path) -> None:
        for engine in list(self._engines.values()):
            engine.attach_tools(name, command, directory)

    def has_tools(self, name: str, directory: Path) -> bool:
        return all(
            engine.has_tools(name, directory) for engine in list(self._engines.values())
        )
