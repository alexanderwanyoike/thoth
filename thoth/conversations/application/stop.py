from thoth.conversations.ports import Asks


class Stop:
    """Stop the answer under way."""

    def __init__(self, harness: Asks) -> None:
        self._harness = harness

    def stop(self) -> None:
        self._harness.stop()
