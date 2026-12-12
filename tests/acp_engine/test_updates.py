from acp.schema import PermissionOption, ToolCallProgress, ToolCallUpdate

from thoth.engine import ToolFinished
from thoth.engine.adapters.acp_engine.updates import UpdateReader


def test_a_failed_step_with_no_text_still_says_it_failed() -> None:
    failed = ToolCallProgress(
        session_update="tool_call_update", tool_call_id="c1", status="failed"
    )
    read = UpdateReader({}).read("ses", failed)
    assert isinstance(read, ToolFinished)
    assert read.error


def test_a_request_for_a_call_not_seen_takes_its_own_title() -> None:
    call = ToolCallUpdate(tool_call_id="c1", title="rm -rf build")
    allow = PermissionOption(option_id="a", name="Allow", kind="allow_once")
    requested = UpdateReader({}).requested("ses", call, [allow])
    assert requested.resources == ("rm -rf build",)
    assert not requested.named
