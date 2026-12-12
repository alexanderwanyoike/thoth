"""What a file holds, from its first bytes: the images and videos Thoth
attaches, as the Engines and the window take them.

Written here, not taken from a library: the few kinds Thoth attaches have
fixed signatures, and the libraries that know every kind need libmagic or
have not been released in years."""

#: Why a file was not attached, whoever finds out.
NOT_ATTACHABLE = "Thoth can attach images and videos only"

_STARTS = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"\x1a\x45\xdf\xa3", "video/webm"),
)
#: ISO base media files say their brand after "ftyp", at byte 4. Audio,
#: HEIF and camera raw files use the same box, so only video brands count.
_BRANDS = {
    **dict.fromkeys(
        (b"isom", b"iso2", b"iso3", b"iso4", b"iso5", b"iso6", b"mp41", b"mp42"),
        "video/mp4",
    ),
    **dict.fromkeys(
        (b"avc1", b"M4V ", b"M4VP", b"dash", b"mmp4", b"MSNV"), "video/mp4"
    ),
    **dict.fromkeys((b"3gp4", b"3gp5", b"3gp6"), "video/3gpp"),
    b"3g2a": "video/3gpp2",
    b"qt  ": "video/quicktime",
}


def media_type_of(head: bytes) -> str | None:
    """The media type of an image or a video that starts with ``head``; None
    for anything else."""
    for start, media_type in _STARTS:
        if head.startswith(start):
            return media_type
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    if head[4:8] == b"ftyp":
        return _BRANDS.get(head[8:12])
    return None
