from pathlib import Path
from typing import cast

from thoth.conversations import Attachment
from thoth.way_in.remote_error import RemoteError
from thoth.way_in.socket_area import SocketArea

#: What a route answers when its work refuses; see Route.
_REFUSED = -32000


class SocketAttachments(SocketArea):
    def keep(self, source: Path, name: str) -> Attachment:
        try:
            return cast(Attachment, self._call("attachments.keep", source, name))
        except RemoteError as error:
            if error.code == _REFUSED:
                raise ValueError(str(error)) from error
            raise
