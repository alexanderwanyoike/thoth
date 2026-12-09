CARD_ALREADY_ANSWERED = -32004
NO_SUCH_PROGRAM = -32005


class RemoteError(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
