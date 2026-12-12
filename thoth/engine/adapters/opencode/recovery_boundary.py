"""Keep the active session tree and completed text during stream recovery."""

from threading import get_ident
from typing import Any


class RecoveryBoundary:
    def __init__(self) -> None:
        self.active: dict[str, list[str]] = {}
        self._owner = get_ident()
        self._text: dict[str, set[tuple[str, int]]] = {}

    def remember(self, session: str, messages: list[dict[str, Any]]) -> None:
        if get_ident() != self._owner:
            return
        captured = set()
        for message in messages:
            if message.get("type") != "assistant":
                continue
            text = (part for part in message["content"] if part["type"] == "text")
            for ordinal, part in enumerate(text):
                if part["text"]:
                    captured.add((message["id"], ordinal))
        self._text[session] = captured

    def includes(self, event: dict[str, Any]) -> bool:
        kind, data = event.get("type"), event.get("data", {})
        session = data.get("sessionID")
        if kind in (
            "session.execution.succeeded",
            "session.execution.interrupted",
            "session.execution.failed",
        ):
            self._text.pop(session, None)
        return kind == "session.text.delta" and (
            data.get("assistantMessageID"),
            data.get("ordinal", 0),
        ) in self._text.get(session, set())
