import asyncio
import queue

import pytest
from acp.schema import (
    CancelElicitationResponse,
    DeniedOutcome,
    ElicitationFormSessionMode,
    ElicitationSchema,
    ElicitationUrlSessionMode,
    PermissionOption,
    RequestPermissionResponse,
    ToolCallUpdate,
)

from thoth.engine import Event
from thoth.engine.adapters.acp_engine.thoth_client import ThothClient
from thoth.engine.adapters.acp_engine.updates import UpdateReader

ALLOW = [PermissionOption(option_id="a", name="Allow", kind="allow_once")]


def test_stop_answers_what_waits_after_the_agent_withdraws_a_request() -> None:
    async def run() -> RequestPermissionResponse:
        events: queue.Queue[Event | None] = queue.Queue()
        client = ThothClient(events, UpdateReader({}))
        withdrawn = asyncio.create_task(
            client.request_permission("s", ToolCallUpdate(tool_call_id="c1"), ALLOW)
        )
        waiting = asyncio.create_task(
            client.request_permission("s", ToolCallUpdate(tool_call_id="c2"), ALLOW)
        )
        await asyncio.sleep(0)
        withdrawn.cancel()  # As the library does on the agent's $/cancel_request.
        await asyncio.sleep(0)
        await client.cancel("s")
        return await asyncio.wait_for(waiting, 5)

    answered = asyncio.run(run())
    assert answered.outcome == DeniedOutcome(outcome="cancelled")


def test_stop_in_the_same_turn_as_a_withdrawal_still_answers_the_rest() -> None:
    async def run() -> RequestPermissionResponse:
        events: queue.Queue[Event | None] = queue.Queue()
        client = ThothClient(events, UpdateReader({}))
        withdrawn = asyncio.create_task(
            client.request_permission("s", ToolCallUpdate(tool_call_id="c1"), ALLOW)
        )
        waiting = asyncio.create_task(
            client.request_permission("s", ToolCallUpdate(tool_call_id="c2"), ALLOW)
        )
        await asyncio.sleep(0)
        withdrawn.cancel()
        await client.cancel("s")
        return await asyncio.wait_for(waiting, 5)

    answered = asyncio.run(run())
    assert answered.outcome == DeniedOutcome(outcome="cancelled")


def test_a_click_on_a_request_just_withdrawn_says_it_does_not_wait() -> None:
    async def run() -> None:
        client = ThothClient(queue.Queue(), UpdateReader({}))
        withdrawn = asyncio.create_task(
            client.request_permission("s", ToolCallUpdate(tool_call_id="c1"), ALLOW)
        )
        await asyncio.sleep(0)
        withdrawn.cancel()
        await client.answer("s", "c1", "allow_once")

    with pytest.raises(LookupError, match="no request c1 waits"):
        asyncio.run(run())


def test_stop_answers_what_waits_after_the_agent_withdraws_a_form() -> None:
    schema = ElicitationSchema.model_validate(
        {"type": "object", "properties": {"name": {"type": "string"}}}
    )

    async def run() -> object:
        client = ThothClient(queue.Queue(), UpdateReader({}))

        def asked() -> asyncio.Task[object]:
            mode = ElicitationFormSessionMode(session_id="s", requested_schema=schema)
            return asyncio.create_task(client.create_elicitation("Which?", mode))

        withdrawn, waiting = asked(), asked()
        await asyncio.sleep(0)
        withdrawn.cancel()  # As the library does on the agent's $/cancel_request.
        await asyncio.sleep(0)
        await client.cancel("s")
        return await asyncio.wait_for(waiting, 5)

    assert asyncio.run(run()) == CancelElicitationResponse(action="cancel")


def test_a_question_by_web_page_is_refused_as_thoth_does_not_offer_it() -> None:
    mode = ElicitationUrlSessionMode.model_validate(
        {"sessionId": "s", "elicitationId": "e", "url": "https://example.com"}
    )
    client = ThothClient(queue.Queue(), UpdateReader({}))
    with pytest.raises(TypeError, match="no form card for"):
        asyncio.run(client.create_elicitation("Sign in", mode))
