from thoth.conversations import Notice


class SilentNotices:
    def send(self, _session: str, _notice: Notice) -> None:
        pass

    def withdraw(self, _session: str) -> None:
        pass
