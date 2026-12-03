"""Runs the Harness's own tools on stdio.

The Engine spawns this when the Harness registers it; what the tools do is in
thoth/apps/harness_tools.py and thoth/apps/picture_tools.py, where it is
tested.
"""

import sys

import find_thoth

find_thoth.put_on_path()
REPO = find_thoth.REPO

from osiris.apps.tools_command import folder
from osiris.platform import RealFileSystem

# The theme engine's adapter ships with the Osiris tools.
sys.path.insert(0, str(folder(RealFileSystem(), REPO)))

from thoth.bootstrap.tools import main

if __name__ == "__main__":
    main()
