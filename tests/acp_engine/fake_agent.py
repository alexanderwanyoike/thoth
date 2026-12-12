"""A fake Agent CLI: speaks ACP over its stdin and stdout, with answers
scripted by the JSON in its one argument, so no test needs an account."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import time
from typing import Any, cast
from uuid import uuid4

from acp import (
    PROTOCOL_VERSION,
    Agent,
    InitializeResponse,
    NewSessionResponse,
    PromptResponse,
    RequestError,
    run_agent,
)
from acp.interfaces import Client
from acp.schema import (
    AgentMessageChunk,
    AllowedOutcome,
    ClientCapabilities,
    ContentToolCallContent,
    ElicitationFormSessionMode,
    ElicitationSchema,
    ListSessionsResponse,
    PermissionOption,
    SessionInfo,
    TextContentBlock,
    ToolCallProgress,
    ToolCallStart,
    ToolCallUpdate,
    UsageUpdate,
)


class FakeAgent:
    """Only the calls Thoth makes: the library answers any other with
    method-not-found, as a real agent that lacks it would."""

    def __init__(self, script: dict[str, Any]) -> None:
        self._script = script
        #: Each session's folder, by its id.
        self._sessions: dict[str, str] = {}
        #: Set when a held turn ends: the client cancels it, or a steering
        #: call ends it first; with why, as its stop reason.
        self._ending = asyncio.Event()
        self._ended_as: Any = "cancelled"
        self._client: Client
        #: Whether a turn is under way, which steering goes into.
        self._answering = False

    def on_connect(self, conn: Client) -> None:
        self._client = conn

    async def initialize(
        self,
        protocol_version: int,
        client_capabilities: ClientCapabilities | None = None,
        **_: Any,
    ) -> InitializeResponse:
        if self._script.get("silent_start"):
            await asyncio.Event().wait()
        elicitation = client_capabilities and client_capabilities.elicitation
        self._forms = bool(elicitation and elicitation.form)
        steering = {"steering": {"supported": True}}
        return InitializeResponse.model_validate(
            {
                "protocolVersion": PROTOCOL_VERSION,
                **({"_meta": steering} if self._script.get("steering") else {}),
            }
        )

    async def ext_method(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        """Steering, as Claude Code takes it: into the turn under way, or,
        with none, back to the client to send as a prompt."""
        if method != "session/steering" or not self._script.get("steering"):
            raise RequestError.method_not_found(f"_{method}")
        if self._script["steering"] == "fails":
            raise RequestError(-32603, "Session ended")
        if self._script["steering"] == "ends":
            # The turn ends on its own, and its end reaches the client
            # before this call's answer does.
            self._ended_as = "end_turn"
            self._ending.set()
            await asyncio.sleep(0.5)
        # "late" stands for a turn that ended as the steering call was sent.
        if not self._answering or self._script["steering"] in ("late", "ends"):
            return {"outcome": "promptRequired", "reason": "noRunningTurn"}
        await self._say(params["sessionId"], f"steered: {params['prompt'][0]['text']}")
        return {"outcome": "injected"}

    async def new_session(self, cwd: str, **_: Any) -> NewSessionResponse:
        session_id = uuid4().hex
        self._sessions[session_id] = cwd
        return NewSessionResponse(session_id=session_id)

    async def list_sessions(self, **_: Any) -> ListSessionsResponse:
        """Every session, titled as the script says, last changed at noon."""
        if self._script.get("silent"):
            await asyncio.Event().wait()
        return ListSessionsResponse(
            sessions=[
                SessionInfo(
                    session_id=session_id,
                    cwd=cwd,
                    title=self._script.get("title"),
                    updated_at="2026-12-12T12:00:00Z",
                )
                for session_id, cwd in self._sessions.items()
            ]
        )

    async def prompt(
        self, session_id: str, prompt: list[Any], **_: Any
    ) -> PromptResponse:
        if "error" in self._script:
            raise RequestError(-32000, self._script["error"])
        self._answering = True
        try:
            return await self._answer(session_id, prompt)
        finally:
            self._answering = False

    async def _answer(self, session_id: str, prompt: list[Any]) -> PromptResponse:
        if self._script.get("echo"):
            heard = " + ".join(block.text for block in prompt)
            await self._say(session_id, f"heard: {heard}")
        if self._script.get("say_forms"):
            await self._say(session_id, "forms" if self._forms else "no forms")
        if self._script.get("deaf"):
            # Blocks the agent's loop, so it reads no more of its input.
            time.sleep(30)
        await self._steps(session_id)
        if self._script.get("die"):
            os._exit(1)
        if self._script.get("hold"):
            await self._ending.wait()
            return PromptResponse(stop_reason=self._ended_as)
        return PromptResponse(stop_reason="end_turn")

    async def _steps(self, session_id: str) -> None:
        """The answer's steps, in the order the script gives them."""
        for step in self._script.get("answer", ()):
            if isinstance(step, str):
                await self._say(session_id, step)
            elif "usage" in step:
                await self._client.session_update(
                    session_id=session_id,
                    update=UsageUpdate.model_validate(
                        {"sessionUpdate": "usage_update", **step["usage"]}
                    ),
                )
            elif "fail" in step:
                raise RequestError(-32000, step["fail"])
            elif "form" in step:
                await self._say(
                    session_id, await self._formed(session_id, step["form"])
                )
            else:
                await self._call(session_id, step)

    async def _asked(self, session_id: str, tool: dict[str, Any]) -> str:
        """Asks permission with the options the script gives, and says the
        one chosen, or that the client cancelled."""
        answered = await self._client.request_permission(
            session_id=session_id,
            tool_call=ToolCallUpdate(tool_call_id=tool["id"], kind=tool.get("kind")),
            options=[_option(option) for option in tool["ask"]],
        )
        outcome = answered.outcome
        return outcome.option_id if isinstance(outcome, AllowedOutcome) else "cancelled"

    async def _formed(self, session_id: str, form: dict[str, Any]) -> str:
        """Asks the person through a form, and says the answer as JSON."""
        answered = await self._client.create_elicitation(
            message=form["message"],
            mode=ElicitationFormSessionMode(
                session_id=session_id,
                requested_schema=ElicitationSchema.model_validate(form["schema"]),
            ),
        )
        return json.dumps(
            {"action": answered.action, "content": getattr(answered, "content", None)}
        )

    async def cancel(self, session_id: str, **_: Any) -> None:
        self._ending.set()

    async def _say(self, session_id: str, text: str) -> None:
        await self._client.session_update(
            session_id=session_id,
            update=AgentMessageChunk(
                session_update="agent_message_chunk",
                content=TextContentBlock(type="text", text=text),
            ),
        )

    async def _call(self, session_id: str, tool: dict[str, Any]) -> None:
        """A tool call, as an agent reports one: started, asked about if the
        script says so, then done."""
        await self._client.session_update(
            session_id=session_id,
            update=ToolCallStart(
                session_update="tool_call",
                tool_call_id=tool["id"],
                title=tool.get("title", ""),
                name=tool.get("name"),
                kind=tool.get("kind", "other"),
                status="in_progress",
                raw_input=tool.get("input", {}),
            ),
        )
        if "ask" in tool:
            await self._say(session_id, await self._asked(session_id, tool))
        await self._client.session_update(
            session_id=session_id,
            update=ToolCallProgress(
                session_update="tool_call_update",
                tool_call_id=tool["id"],
                status="failed" if tool.get("fails") else "completed",
                content=[
                    ContentToolCallContent(
                        type="content",
                        content=TextContentBlock(
                            type="text", text=tool.get("output", "")
                        ),
                    )
                ],
            ),
        )


def _option(option: str | dict[str, str]) -> PermissionOption:
    """A kind alone is also its id; a dict gives both."""
    given = {"id": option, "kind": option} if isinstance(option, str) else option
    kind: Any = given["kind"]  # A script's kind is what ACP names it.
    return PermissionOption(option_id=given["id"], name=given["id"], kind=kind)


if __name__ == "__main__":
    if json.loads(sys.argv[1]).get("linger"):
        # A program of its own session keeps the agent's output open after
        # the agent ends, as a tool's background process might.
        subprocess.Popen(["sleep", "20"], start_new_session=True)
    asyncio.run(run_agent(cast(Agent, FakeAgent(json.loads(sys.argv[1])))))
