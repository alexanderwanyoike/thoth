from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class PeerLifecycle:
    connected: Callable[[str], None] = lambda _: None
    disconnected: Callable[[str], None] = lambda _: None


NO_PEER_EVENTS = PeerLifecycle()
