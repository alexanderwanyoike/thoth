from dataclasses import dataclass


@dataclass(frozen=True)
class Asking:
    """An action the Engine's rules ask about, held until the person answers its
    card."""

    session: str
    request: str
    action: str
    resources: tuple[str, ...]
    call: str = ""
    #: Patterns that would allow it again without asking, as the Engine suggests.
    patterns: tuple[str, ...] = ()
    #: Whether the Engine takes Always allow for it.
    always: bool = True
    #: Whether its tool has an Osiris name; Auto mode never allows one without.
    named: bool = True
