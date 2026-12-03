"""Runs the Harness's own tools on stdio.

The Engine spawns this when the Harness registers it; what the tools do is in
thoth/apps/harness_tools.py and thoth/apps/picture_tools.py, where it is
tested.
"""

import sys
from datetime import date

import find_thoth

find_thoth.put_on_path()
REPO = find_thoth.REPO

from osiris.apps.tools_command import folder
from osiris.platform import RealFileSystem

# The theme engine's adapter ships with the Osiris tools.
sys.path.insert(0, str(folder(RealFileSystem(), REPO)))

from osiris.platform import SystemIdentity, UrllibClient
from theme_store import EngineStore

from thoth.apps.harness_tools import server
from thoth.log import LOG_FILE, HarnessLog
from thoth.media.catalog import FalCatalog
from thoth.media.connected import ConnectedFal
from thoth.media.fal import FalImages
from thoth.media.key import fal_key
from thoth.media.pictures import Pictures
from thoth.proposals import SKILLS
from thoth.trust import auto_mode_on

if __name__ == "__main__":
    files, home = RealFileSystem(), SystemIdentity().home
    # A picture takes seconds, and longer when FAL is busy.
    http = UrllibClient(timeout=120)
    catalog = FalCatalog(http, lambda: fal_key(files, home))
    fal = ConnectedFal(
        files,
        home,
        lambda key, before: FalImages(http, key, catalog.spec, before),
        date.today,
    )
    server(
        HarnessLog(files, home / LOG_FILE),
        skill_taken=lambda name: files.exists(home / SKILLS / name),
        auto_mode=auto_mode_on(files, home),
        store=EngineStore(),
        pictures=Pictures(fal, files, home, catalog),
    ).run()
