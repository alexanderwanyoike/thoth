from dataclasses import dataclass

from thoth.permissions import AdminRequest


@dataclass(frozen=True)
class AdminOpened:
    session: str
    request: AdminRequest
