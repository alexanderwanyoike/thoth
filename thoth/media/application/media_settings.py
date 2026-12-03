from thoth.media.ports import FalKey, LimitSetting


class MediaSettings:
    """Connecting FAL with a key, and the daily limit on paid pictures."""

    def __init__(self, key: FalKey, limit: LimitSetting) -> None:
        self._key = key
        self._limit = limit

    def connected(self) -> bool:
        return self._key.read() is not None

    def save_key(self, key: str) -> None:
        self._key.save(key)

    def remove_key(self) -> None:
        self._key.remove()

    def limit(self) -> int | None:
        return self._limit.read()

    def set_limit(self, images: int | None) -> None:
        self._limit.set(images)
