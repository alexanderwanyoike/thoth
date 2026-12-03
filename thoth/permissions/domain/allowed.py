from dataclasses import dataclass


@dataclass(frozen=True)
class Allowed:
    session: str
    action: str
    resources: tuple[str, ...]
    call: str = ""
