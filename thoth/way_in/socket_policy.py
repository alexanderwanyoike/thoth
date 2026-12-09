from dataclasses import dataclass


@dataclass(frozen=True)
class SocketPolicy:
    """What a socket's peers may do: answer an admin password only on the box."""

    on_box: bool = True


BOX = SocketPolicy()
