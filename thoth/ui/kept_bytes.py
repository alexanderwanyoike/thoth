import os
import stat
from pathlib import Path

#: The largest picture the window reads; a larger one shows as a tile.
LIMIT = 64 * 1024 * 1024


def kept_bytes(path: Path) -> bytes | None:
    """A kept picture's bytes, read through one descriptor that follows no
    link in the last part and is a regular file; None for anything else."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    except OSError:
        return None
    with os.fdopen(descriptor, "rb") as kept:
        try:
            if not stat.S_ISREG(os.fstat(kept.fileno()).st_mode):
                return None
            data = kept.read(LIMIT + 1)
        except OSError:
            return None
    return data if len(data) <= LIMIT else None
