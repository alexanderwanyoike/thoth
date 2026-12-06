from thoth.conversations.ports import Asks


class TakeBack:
    """Take a waiting message back from the Engine."""

    def __init__(self, harness: Asks) -> None:
        self._harness = harness

    def take_back(self, session: str, message: str) -> None:
        self._harness.withdraw(session, message)
