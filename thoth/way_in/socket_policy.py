from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class SocketPolicy:
    """What a socket's peers may do, and how their calls run.

    ``on_box``: whether a peer may answer an admin password. ``in_order``:
    calls that run on the main loop anyway, which run there as they arrive,
    so one connection's calls keep their order. Any other call runs on its
    own thread; JSON-RPC promises no order, so a client that needs a call
    done first waits for its reply.
    """

    on_box: bool = True
    in_order: frozenset[str] = frozenset()
    #: Told when a Screen newer than the service says Hello and is refused.
    on_newer_screen: Callable[[], None] = lambda: None


BOX = SocketPolicy()
