from dataclasses import dataclass


@dataclass(frozen=True)
class ConversationRefreshed:
    session: str
    history: bool = False
    removed: bool = False
