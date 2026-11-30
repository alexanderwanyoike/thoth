"""Whether Thoth was upgraded under a window that lives for the session.

thoth-setup rewrites MARKER as its last step, as osiris-setup does its own.
The window watches both: it runs on Osiris's code and Thoth's, and either can
be upgraded without the other.
"""

from __future__ import annotations

from pathlib import Path

from osiris.platform import FileSystem

import thoth

MARKER = Path("/usr/share/thoth/setup-ran")


def mark_setup(files: FileSystem, now: int) -> None:
    """Record a run of thoth-setup, ``now`` in nanoseconds telling it from
    any other of the same version."""
    files.write(MARKER, f"{thoth.__version__} {now}\n")
