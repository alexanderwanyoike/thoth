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


def attachments_in(forms: object) -> tuple[Attachment, ...]:
    """The attachments a turn's forms name, leaving out any form whose fields
    are missing or of the wrong types."""
    if not isinstance(forms, list):
        return ()
    return tuple(decode_attachment(form) for form in forms if _well_formed(form))


def _well_formed(form: object) -> bool:
    if not isinstance(form, dict):
        return False
    texts = ("id", "mime", "name", "path")
    size = form.get("size")
    return (
        all(isinstance(form.get(key), str) for key in texts)
        and isinstance(size, int)
        and not isinstance(size, bool)
    )
