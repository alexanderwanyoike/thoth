from thoth.conversations.domain import Conversation
from thoth.conversations.ports import Picks
from thoth.engine import ReferenceRefused
from thoth.picker import Reference


def offered_only(
    picks: Picks, conversation: Conversation, references: tuple[Reference, ...]
) -> None:
    """Refuse a question that names what @ does not offer in its
    Conversation's folder: a Screen names a pick by its path or URI, and the
    Engine reads it to the model."""
    unpicked = picks.unpicked(references, conversation.folder)
    if unpicked is not None:
        label = unpicked.entry.label
        raise ReferenceRefused(f"Pick {label} again with @: it is not offered here.")
