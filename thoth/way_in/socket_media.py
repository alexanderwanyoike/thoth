from typing import cast

from thoth.way_in.socket_area import SocketArea


class SocketMedia(SocketArea):
    def connected(self) -> bool:
        return cast(bool, self._call("media.connected"))

    def save_key(self, key: str) -> None:
        self._call("media.save_key", key)

    def remove_key(self) -> None:
        self._call("media.remove_key")

    def limit(self) -> int | None:
        return cast(int | None, self._call("media.limit"))

    def set_limit(self, images: int | None) -> None:
        self._call("media.set_limit", images)
