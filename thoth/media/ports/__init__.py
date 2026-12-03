"""What the media module's use cases need from outside."""

from thoth.media.ports.limit import Limit
from thoth.media.ports.settings import FalKey, LimitSetting

__all__ = ["FalKey", "Limit", "LimitSetting"]
