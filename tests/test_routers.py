"""The routers bootstrap builds."""

import pytest

from tests.test_engine_router import CLAUDE, ClaudeEngine
from thoth.bootstrap.not_connected import NotConnected
from thoth.bootstrap.routers import routers
from thoth.engine import EngineError


class Log:
    def __init__(self) -> None:
        self.written: list[tuple[str, dict[str, object]]] = []

    def write(self, kind: str, **fields: object) -> None:
        self.written.append((kind, fields))

    def forget(self, session: str) -> None:
        pass


def test_a_call_a_plan_engine_refuses_is_in_the_thoth_log() -> None:
    log = Log()
    engines, _ = routers("opencode", NotConnected(), log)
    engines.use("claude", ClaudeEngine(), plan=True)
    with pytest.raises(EngineError):
        engines.start(CLAUDE)
    assert log.written == [
        (
            "plan_refused",
            {
                "call": "start",
                "engine": "claude",
                "caller": "test_routers.py:"
                + "test_a_call_a_plan_engine_refuses_is_in_the_thoth_log",
            },
        )
    ]
