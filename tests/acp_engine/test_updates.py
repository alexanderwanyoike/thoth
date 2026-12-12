from acp.schema import PermissionOption, ToolCallProgress, ToolCallStart, ToolCallUpdate

from thoth.engine import Action, ToolFinished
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


def test_a_request_takes_its_own_title_over_the_one_its_call_started_with() -> None:
    reader = UpdateReader({"Bash": Action.COMMAND})
    reader.read(
        "ses",
        ToolCallStart(
            session_update="tool_call", tool_call_id="c1", title="Terminal", name="Bash"
        ),
    )
    call = ToolCallUpdate(tool_call_id="c1", title="sudo pacman -Syu")
    allow = PermissionOption(option_id="a", name="Allow", kind="allow_once")
    requested = reader.requested("ses", call, [allow])
    assert requested.resources == ("sudo pacman -Syu",)
    assert requested.action == Action.COMMAND
    assert requested.named
