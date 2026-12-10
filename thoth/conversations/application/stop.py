from thoth.conversations.ports import Asks


class Stop:
    """Stop the answer under way."""

    def __init__(self, harness: Asks) -> None:
        self._harness = harness

    def stop(self, session: str | None) -> None:
        self._harness.stop(session)
