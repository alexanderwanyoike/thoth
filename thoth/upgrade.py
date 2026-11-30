"""The mark each run of thoth-setup leaves for a window already running.

osiris-setup leaves its own (osiris/provision/upgrade.py). The window watches
both, because it runs on Osiris's code and Thoth's, and either can be upgraded
without the other.
"""

from __future__ import annotations

from pathlib import Path

from osiris.platform import FileSystem

import thoth

MARKER = Path("/usr/share/thoth/setup-ran")


def mark_setup(files: FileSystem, now: int) -> None:
    """Mark a run of thoth-setup. ``now``, in nanoseconds, makes each mark
    different, even for the same version."""
    files.write(MARKER, f"{thoth.__version__} {now}\n")
