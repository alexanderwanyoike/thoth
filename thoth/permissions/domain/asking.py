from dataclasses import dataclass

from thoth.engine import PermissionRequest


@dataclass(frozen=True)
class Asking(PermissionRequest):
    """An action the Engine's rules ask about, held until the person answers its
    card."""

    #: Whether its tool has an Osiris name; Auto mode never allows one without.
    named: bool = True
