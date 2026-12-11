"""One Engine's place in the router: each connect of it reaches the Harness
as the router, naming only that Engine's Conversations."""

from tests.test_engine_router import CLAUDE, ClaudeEngine
from tests.test_harness import FakeEngine
from thoth.bootstrap.engine_slot import EngineSlot
from thoth.engine.application.engine_router import EngineRouter


class Harness:
    def __init__(self) -> None:
        self.given: list[tuple[object, bool, object]] = []

    def reconnect(self, engine, *, restarted, ours) -> None:
        self.given.append((engine, restarted, ours))


def test_a_connect_of_one_engine_names_only_its_own_conversations() -> None:
    router, harness = EngineRouter(), Harness()
    EngineSlot("opencode", router, harness).reconnect(FakeEngine(), restarted=True)
    claude = ClaudeEngine()
    EngineSlot("claude", router, harness).reconnect(claude, restarted=True)

    on_claude = router.start(CLAUDE)
    on_opencode = router.start(None)
    engine, restarted, ours = harness.given[-1]
    assert (engine, restarted) == (router, True)
    assert (ours(on_claude), ours(on_opencode)) == (True, False)
    assert claude.started == [CLAUDE]
