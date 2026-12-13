from pathlib import Path
from typing import cast

from thoth.way_in.remote_error import RemoteError
from thoth.way_in.rpc_client import CALL_TIMEOUT
from thoth.way_in.socket_area import SocketArea

#: Seconds the window waits for a download; 64 MiB on a slow line takes this.
_DOWNLOAD_TIMEOUT = 300


class SocketEmbeds(SocketArea):
    def fetched(self, address: str) -> Path:
        return cast(
            Path,
            self._refused_as_value(
                "embeds.fetched",
                address,
                _DOWNLOAD_TIMEOUT,
                "The download took too long",
            ),
        )

    def allowed(self, site: str) -> bool:
        return cast(bool, self._refused_as_value("embeds.allowed", site))

    def allow(self, site: str) -> None:
        self._refused_as_value("embeds.allow", site)

    def _refused_as_value(
        self,
        method: str,
        argument: str,
        timeout: float = CALL_TIMEOUT,
        late: str = "The service did not answer in time",
    ) -> object:
        """A refusal or a timeout as a ValueError with its reason, which the
        window shows in place of the picture."""
        try:
            return self._call(method, argument, timeout=timeout)
        except RemoteError as error:
            raise ValueError(str(error)) from error
        except TimeoutError as error:
            raise ValueError(late) from error
