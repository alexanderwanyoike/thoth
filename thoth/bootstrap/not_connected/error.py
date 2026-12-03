class EngineNotConnected(Exception):
    """Raised for what needs a running service before the Engine connects."""

    def __init__(self) -> None:
        super().__init__("The Engine has not connected yet.")
