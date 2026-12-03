"""Puts Osiris and Thoth on the path for the scripts in this folder.

They run from the repository or from /usr/share/osiris/harness on a machine;
Osiris's library is then in /usr/share/osiris/lib and Thoth's in
/usr/share/thoth/lib.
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
