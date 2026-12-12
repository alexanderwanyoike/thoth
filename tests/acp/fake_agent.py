"""A fake Agent CLI: speaks ACP over its stdin and stdout, with answers
scripted by the JSON in its one argument, so no test needs an account."""

from __future__ import annotations

import asyncio
import json
import sys
from typing import Any, cast
from uuid import uuid4

from acp import (
    PROTOCOL_VERSION,
    Agent,
    InitializeResponse,
    NewSessionResponse,
    PromptResponse,
    run_agent,
)
from acp.interfaces import Client
from acp.schema import AgentMessageChunk, TextContentBlock


class FakeAgent:
    """Only the calls Thoth makes: the library answers any other with
    method-not-found, as a real agent that lacks it would."""

    def __init__(self, script: dict[str, Any]) -> None:
        self._script = script
        self._client: Client

    def on_connect(self, conn: Client) -> None:
        self._client = conn

    async def initialize(self, protocol_version: int, **_: Any) -> InitializeResponse:
        return InitializeResponse(protocol_version=PROTOCOL_VERSION)

    async def new_session(self, cwd: str, **_: Any) -> NewSessionResponse:
        return NewSessionResponse(session_id=uuid4().hex)

    async def prompt(
        self, session_id: str, prompt: list[Any], **_: Any
    ) -> PromptResponse:
        for text in self._script.get("answer", ()):
            await self._client.session_update(
                session_id=session_id,
                update=AgentMessageChunk(
                    session_update="agent_message_chunk",
                    content=TextContentBlock(type="text", text=text),
                ),
            )
        return PromptResponse(stop_reason="end_turn")


if __name__ == "__main__":
    asyncio.run(run_agent(cast(Agent, FakeAgent(json.loads(sys.argv[1])))))
