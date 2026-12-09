from thoth.media import MediaSettings


class InProcessMedia:
    def __init__(self, settings: MediaSettings) -> None:
        self._settings = settings

    def connected(self) -> bool:
        return self._settings.connected()

    def save_key(self, key: str) -> None:
        self._settings.save_key(key)

    def remove_key(self) -> None:
        self._settings.remove_key()

    def limit(self) -> int | None:
        return self._settings.limit()

    def set_limit(self, images: int | None) -> None:
        self._settings.set_limit(images)
