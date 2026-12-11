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
    router, harness = EngineRouter(lambda **_fields: None), Harness()
    EngineSlot("opencode", router, harness).reconnect(FakeEngine(), restarted=True)
    claude = ClaudeEngine()
    EngineSlot("claude", router, harness).reconnect(claude, restarted=True)

    on_claude = router.start(CLAUDE)
    on_opencode = router.start(None)
    engine, restarted, ours = harness.given[-1]
    assert (engine, restarted) == (router, True)
    assert (ours(on_claude), ours(on_opencode)) == (True, False)
    assert claude.started == [CLAUDE]


def test_events_from_two_engines_reach_one_listener() -> None:
    """Each Engine has its own connection and reader thread; all of them
    hand their events to the one main loop."""
    import threading

    from tests.test_engine_connection import FakeEngine as Streaming, FakeLog, Listener
    from thoth.bootstrap.connection import Connected, EngineConnection
    from thoth.engine import Stopped

    router, harness, listener = (
        EngineRouter(lambda **_fields: None),
        Harness(),
        Listener(),
    )
    connections = [
        EngineConnection(
            lambda engine=engine, pid=pid: Connected(
                engine=engine, accounts=object(), pid=pid
            ),
            wait=lambda: None,
            harness=EngineSlot(name, router, harness),
            log=FakeLog(),
        )
        for name, engine, pid in (
            ("opencode", Streaming(Stopped("ses_1")), 1),
            ("claude", Streaming(Stopped("claude_1")), 2),
        )
    ]
    readers = [
        threading.Thread(target=connection.run_once, args=(listener,))
        for connection in connections
    ]
    for reader in readers:
        reader.start()
    for reader in readers:
        reader.join(timeout=5)

    events = {seen for kind, seen in listener.seen if kind == "event"}
    assert events == {Stopped("ses_1"), Stopped("claude_1")}
    assert len(harness.given) == 2
