from dataclasses import dataclass


@dataclass(frozen=True)
class Refused:
    session: str
    action: str
    resources: tuple[str, ...]
    call: str = ""
    reason: str = ""
