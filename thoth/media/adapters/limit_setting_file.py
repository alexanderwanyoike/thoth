from dataclasses import dataclass
from pathlib import Path

from osiris.platform import FileSystem

from thoth.media.adapters.limit_setting import daily_limit, set_daily_limit


@dataclass(frozen=True)
class FileLimitSetting:
    _files: FileSystem
    _home: Path

    def read(self) -> int | None:
        return daily_limit(self._files, self._home)

    def set(self, images: int | None) -> None:
        set_daily_limit(self._files, self._home, images)
