from pathlib import Path
from typing import cast

from thoth.way_in.remote_error import RemoteError
from thoth.way_in.socket_area import SocketArea

#: Seconds the window waits for a download; 64 MiB on a slow line takes this.
_DOWNLOAD_TIMEOUT = 300


class SocketEmbeds(SocketArea):
    def fetched(self, address: str) -> Path:
        try:
            return cast(
                Path,
                self._call("embeds.fetched", address, timeout=_DOWNLOAD_TIMEOUT),
            )
        except RemoteError as error:
            raise ValueError(str(error)) from error
        except TimeoutError as error:
            raise ValueError("The download took too long") from error

    def allowed(self, site: str) -> bool:
        return cast(bool, self._refused_as_value("embeds.allowed", site))

    def allow(self, site: str) -> None:
        self._refused_as_value("embeds.allow", site)

    def _refused_as_value(self, method: str, site: str) -> object:
        try:
            return self._call(method, site)
        except RemoteError as error:
            raise ValueError(str(error)) from error
        except TimeoutError as error:
            raise ValueError("The service did not answer in time") from error
