from osiris.platform import FileSystem
from osiris.provision.upgrade import Upgrade

from thoth.upgrade import MARKER as THOTH_MARKER


def watched_upgrades(files: FileSystem) -> tuple[Upgrade, ...]:
    return Upgrade(files), Upgrade(files, THOTH_MARKER)
