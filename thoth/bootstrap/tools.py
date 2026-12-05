"""Builds Thoth's own tool server, which the Engine spawns on stdio, and runs
it. The launcher in apps/harness calls main()."""

from collections.abc import Callable
from datetime import date
from pathlib import Path

from osiris.apps.session_tools import SessionTools
from osiris.platform import (
    FileSystem,
    HttpClient,
    RealFileSystem,
    SystemIdentity,
    UrllibClient,
)
from osiris.themes.store import ThemeStore

from thoth.apps.harness_tools import server
from thoth.log import LOG_FILE, HarnessLog
from thoth.media import LimitedMaker, Pictures
from thoth.media.adapters.catalog import FalCatalog
from thoth.media.adapters.connected import ConnectedFal
from thoth.media.adapters.fal import FalImages
from thoth.media.adapters.key import fal_key
from thoth.media.adapters.limit import todays_limit
from thoth.media.adapters.model_choice_file import FileModelChoice
from thoth.media.adapters.picture_folder import PictureFolder
from thoth.media.domain.model_spec import ModelSpec
from thoth.permissions.adapters.auto_mode_file import AutoModeFile
from thoth.proposals import SKILLS


def connected_fal(
    files: FileSystem,
    home: Path,
    http: HttpClient,
    spec: Callable[[str], ModelSpec],
    today: Callable[[], date],
) -> ConnectedFal:
    limit = todays_limit(files, home, today)
    # The key first, so a person with none is told so even at the limit.
    return ConnectedFal(
        files, home, lambda key: LimitedMaker(FalImages(http, key, spec), limit)
    )


def build(
    files: FileSystem, home: Path, http: HttpClient, store: ThemeStore
) -> SessionTools:
    catalog = FalCatalog(http, lambda: fal_key(files, home))
    fal = connected_fal(files, home, http, catalog.spec, date.today)
    return server(
        HarnessLog(files, home / LOG_FILE),
        skill_taken=lambda name: files.exists(home / SKILLS / name),
        auto_mode=AutoModeFile(files, home).auto_mode(),
        store=store,
        pictures=Pictures(
            fal, catalog, FileModelChoice(files, home), PictureFolder(files, home)
        ),
    )


def main() -> None:
    # The theme engine's adapter is on the path only once the launcher has
    # found the Osiris tools, so it is imported here, not at the top.
    from theme_store import EngineStore

    # A picture takes seconds, and longer when FAL is busy.
    http = UrllibClient(timeout=120)
    build(RealFileSystem(), SystemIdentity().home, http, EngineStore()).run()
