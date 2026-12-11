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


def test_the_history_holds_every_engines_conversations_each_naming_its_engine() -> None:
    from thoth.engine import Past

    routed, opencode, claude = router()
    claude.conversations = lambda: [Past("claude_9", "a plan", Path("/home"), 2.0)]
    found = routed.conversations()
    assert [(past.session, past.engine) for past in found] == [
        ("claude_9", "claude"),
        ("ses_1", "opencode"),
    ]
    routed.send("claude_9", "go on")
    assert claude.sent == [("claude_9", "go on")]


def test_running_conversations_route_to_the_engine_that_runs_them() -> None:
    routed, _, claude = router()
    claude.active_sessions = lambda: frozenset({"claude_3"})
    assert "claude_3" in routed.active_sessions()
    assert routed.engine_of("claude_3") == "claude"


def test_a_conversation_can_do_what_its_own_engine_can() -> None:
    from thoth.engine import Abilities

    routed, _, claude = router()
    cannot = Abilities(go_back=False, take_back=False)
    claude.abilities = lambda: cannot
    on_claude = routed.start(CLAUDE)
    on_opencode = routed.start(None)
    assert routed.abilities_of(on_claude) == cannot
    assert routed.abilities_of(on_opencode) == Abilities()
