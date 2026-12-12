from pathlib import Path
from typing import cast

from thoth.conversations import Attachment
from thoth.way_in.socket_area import SocketArea


class SocketAttachments(SocketArea):
    def keep(self, source: Path, name: str) -> Attachment:
        return cast(Attachment, self._call("attachments.keep", source, name))
