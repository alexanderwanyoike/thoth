"""Puts Osiris and Thoth on the path for the scripts in this folder.

They run from the repository or from /usr/share/osiris/harness on a machine;
Osiris's library is then in /usr/share/osiris/lib, Thoth's in
/usr/share/thoth/lib, and Osiris's theme engine, which the window imports, in
/usr/share/osiris/themes.
"""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def put_on_path() -> None:
    for name, installed in (
        ("osiris", Path("/usr/share/osiris/lib")),
        ("thoth", Path("/usr/share/thoth/lib")),
    ):
        for candidate in (installed, REPO):
            if (candidate / name).is_dir():
                sys.path.insert(0, str(candidate))
                break
    themes = Path("/usr/share/osiris/themes")
    if themes.is_dir():
        sys.path.insert(0, str(themes))
