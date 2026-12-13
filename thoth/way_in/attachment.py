from pathlib import Path
from typing import TypedDict

from thoth.engine import Attachment


class AttachmentForm(TypedDict):
    id: str
    mime: str
    name: str
    path: str
    size: int


def encode_attachment(attachment: Attachment) -> AttachmentForm:
    return {
        "id": attachment.id,
        "mime": attachment.mime,
        "name": attachment.name,
        "path": str(attachment.path),
        "size": attachment.size,
    }


def decode_attachment(form: AttachmentForm) -> Attachment:
    return Attachment(
        form["id"], form["mime"], form["name"], Path(form["path"]), form["size"]
    )
