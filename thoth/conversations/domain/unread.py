from thoth.engine import Failed, Finished


def becomes_unread(change: object, *, looking: bool) -> bool:
    """An answer that ended while the person was not looking at it."""
    return not looking and isinstance(change, Finished | Failed)
