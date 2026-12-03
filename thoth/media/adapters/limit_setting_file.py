from pathlib import Path

from osiris.platform import FileSystem

from thoth.media.adapters.limit_setting import daily_limit, set_daily_limit


class FileLimitSetting:
    def __init__(self, files: FileSystem, home: Path) -> None:
        self._files = files
        self._home = home

    def read(self) -> int | None:
        return daily_limit(self._files, self._home)

    def set(self, images: int | None) -> None:
        set_daily_limit(self._files, self._home, images)
