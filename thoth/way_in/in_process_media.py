from thoth.media import MediaSettings


class InProcessMedia:
    def __init__(self, settings: MediaSettings) -> None:
        self._settings = settings

    def connected(self) -> bool:
        return self._settings.connected()
