from dataclasses import dataclass


@dataclass(frozen=True)
class AdminClosed:
    session: str
    expired: bool
