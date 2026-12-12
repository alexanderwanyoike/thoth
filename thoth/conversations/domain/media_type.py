"""What a file holds, from its first bytes: the images and videos Thoth
attaches, as the Engines and the window take them.

Written here, not taken from a library: the few kinds Thoth attaches have
fixed signatures, and the libraries that know every kind need libmagic or
have not been released in years."""

_STARTS = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"\x1a\x45\xdf\xa3", "video/webm"),
)
#: ISO base media files say their brand after "ftyp", at byte 4.
_BRANDS = {b"qt  ": "video/quicktime", b"avif": None, b"avis": None, b"heic": None}


def media_type_of(head: bytes) -> str | None:
    """The media type of an image or a video that starts with ``head``; None
    for anything else."""
    for start, media_type in _STARTS:
        if head.startswith(start):
            return media_type
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    if head[4:8] == b"ftyp":
        return _BRANDS.get(head[8:12], "video/mp4")
    return None
