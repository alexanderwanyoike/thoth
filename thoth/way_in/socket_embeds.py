from pathlib import Path
from typing import cast

from thoth.way_in.remote_error import RemoteError
from thoth.way_in.socket_area import SocketArea


class SocketEmbeds(SocketArea):
    def fetched(self, address: str) -> Path:
        try:
            return cast(Path, self._call("embeds.fetched", address))
        except RemoteError as error:
            raise ValueError(str(error)) from error
