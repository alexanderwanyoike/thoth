"""What a proposed skill's card says, decided without GTK (#154)."""


def outcome(decided: bool | None) -> str | None:
    """What the card says once the person has chosen; None offers the choice."""
    if decided is None:
        return None
    return "Kept among your skills" if decided else "Not kept"
