"""Puts Osiris and Thoth on the path for the scripts in this folder.

They run from the repository or from /usr/share/osiris/harness on a machine;
Osiris's library is then in /usr/share/osiris/lib, Thoth's in
/usr/share/thoth/lib, and Osiris's theme engine, which the window imports, in
/usr/share/osiris/themes.
"""

import sys
from collections.abc import Mapping
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
INSTALLED = {
    "osiris": Path("/usr/share/osiris/lib"),
    "thoth": Path("/usr/share/thoth/lib"),
}
THEMES = Path("/usr/share/osiris/themes")


def library_folders(repo: Path, installed: Mapping[str, Path]) -> list[Path]:
    """The checkout comes first, so a developer runs the code they edit. An
    installed launcher's repository is /usr/share, which has osiris and thoth
    folders that are not the packages, hence the __init__.py."""
    found = []
    for name, folder in installed.items():
        for candidate in (repo, folder):
            if (candidate / name / "__init__.py").is_file():
                found.append(candidate)
                break
    return found


def put_on_path() -> None:
    for folder in library_folders(REPO, INSTALLED):
        sys.path.insert(0, str(folder))
    if THEMES.is_dir():
        sys.path.insert(0, str(THEMES))
