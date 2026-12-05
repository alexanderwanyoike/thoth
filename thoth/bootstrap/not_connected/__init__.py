"""What stands in for the Engine until it connects (Null Object, in
docs/ARCHITECTURE.md)."""

from thoth.bootstrap.not_connected.connection import NotConnected
from thoth.bootstrap.not_connected.error import EngineNotConnected

__all__ = ["EngineNotConnected", "NotConnected"]
