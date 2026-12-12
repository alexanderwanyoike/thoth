"""A tool's request to run, as the Engine asks it."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PermissionRequest:
    """What the Engine's request event and the card held for the person both
    carry."""

    session: str
    request: str
    action: str
    resources: tuple[str, ...]
    #: The ``ToolCalled`` it asks for; empty when the Engine does not say.
    call: str = ""
    #: Patterns the Engine suggests for allowing it again without asking.
    patterns: tuple[str, ...] = ()
    #: Whether the Engine takes ``Reply.ALWAYS`` for this request.
    always: bool = True
