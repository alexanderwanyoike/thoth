"""The Engine router: each Conversation's calls go to its own Engine."""

from pathlib import Path

from tests.test_harness import FakeEngine
from thoth.engine import ModelRef
from thoth.engine.application.engine_router import EngineRouter

CLAUDE = ModelRef("anthropic", "claude-opus-5-5", "claude")


class ClaudeEngine(FakeEngine):
    """A second Engine, whose session ids are its own."""

    def start(self, model=None, directory=None) -> str:
        super().start(model, directory)
        return f"claude_{len(self.started)}"


def router() -> tuple[EngineRouter, FakeEngine, FakeEngine]:
    opencode, claude = FakeEngine(), ClaudeEngine()
    routed = EngineRouter()
    routed.use("opencode", opencode)
    routed.use("claude", claude)
    return routed, opencode, claude


def test_a_new_conversation_opens_on_the_engine_of_its_model() -> None:
    routed, opencode, claude = router()
    routed.start(CLAUDE, Path("/home/tester"))
    routed.start(None, Path("/home/tester"))
    assert (claude.started, opencode.started) == ([CLAUDE], [None])


def test_each_call_goes_to_the_engine_of_its_conversation() -> None:
    routed, opencode, claude = router()
    on_claude = routed.start(CLAUDE)
    routed.send(on_claude, "hello")
    routed.stop(on_claude)
    assert (claude.sent, opencode.sent) == ([(on_claude, "hello")], [])
    assert routed.engine_of(on_claude) == "claude"
