from acp.schema import ToolCallProgress

from thoth.engine import ToolFinished
from thoth.engine.adapters.acp_engine.updates import UpdateReader


def test_a_failed_step_with_no_text_still_says_it_failed() -> None:
    failed = ToolCallProgress(
        session_update="tool_call_update", tool_call_id="c1", status="failed"
    )
    read = UpdateReader({}).read("ses", failed)
    assert isinstance(read, ToolFinished)
    assert read.error
