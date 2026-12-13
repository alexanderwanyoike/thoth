from thoth.conversations.domain import Conversation, ReferenceRefused
from thoth.conversations.ports import Asks, Picks
from thoth.picker import Reference


def offered_only(
    picks: Picks,
    harness: Asks,
    conversation: Conversation,
    references: tuple[Reference, ...],
) -> None:
    """Refuse a question that names what @ does not offer in the folder its
    Conversation is in now."""
    if not references:
        return
    session = conversation.session
    moved = harness.known_folder(session) if session is not None else None
    unpicked = picks.unpicked(references, moved or conversation.folder)
    if unpicked is not None:
        label = unpicked.entry.label
        raise ReferenceRefused(f"Pick {label} again with @: it is not offered here.")
