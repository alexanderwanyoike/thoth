"""Where the window hears the use cases' reports, on the main loop."""

from collections.abc import Callable
from typing import Protocol


class Subscriptions[Reported](Protocol):
    def subscribe(self, *subscribers: Callable[[Reported], None]) -> None:
        """Hear every change from now on, in the order subscribed."""
        ...

    def deliver(self, change: Reported) -> None:
        """Pass a change to the subscribers now, from the main loop."""
        ...
