from pathlib import Path
from types import SimpleNamespace

from thoth.way_in.in_process_workspace import InProcessWorkspace
from thoth.way_in.workspace_location import WorkspaceLocation

HOME = Path("/home/tester")
PROJECT = HOME / "Code" / "timer"


def test_workspace_location_uses_the_known_folder_or_the_draft() -> None:
    client = InProcessWorkspace(
        SimpleNamespace(
            home=HOME, folder=lambda session: PROJECT if session == "ses_1" else None
        )
    )
    assert client.location("ses_1", None) == WorkspaceLocation(PROJECT, "timer")
    assert client.location(None, PROJECT) == WorkspaceLocation(PROJECT, "timer")
    assert client.location(None, None) == WorkspaceLocation(HOME, "Home")


def test_panel_reads_branch_connectors_and_context_from_the_service() -> None:
    from thoth.accounts import ModelInfo
    from thoth.connectors import State
    from thoth.context import ContextUse
    from thoth.conversations import Conversation, LiveConversations
    from thoth.engine import ModelRef
    from thoth.way_in.panel_read import PanelRead

    live = LiveConversations()
    model = ModelRef("provider", "model")
    conversation = Conversation()
    conversation.model = model
    live.keep("ses_1", conversation)
    context = ContextUse({"questions": 10}, used=100)
    client = InProcessWorkspace(
        SimpleNamespace(
            home=HOME,
            folder=lambda _: PROJECT,
            live=live,
            runner=lambda: SimpleNamespace(capture=lambda *_: "feature"),
            connectors=SimpleNamespace(states=lambda _: {"wiki": State("connected")}),
            contexts=lambda: SimpleNamespace(context_use=lambda _: context),
            models=lambda: [ModelInfo(model, "Model", 1000)],
            default_model=lambda: None,
        )
    )
    assert client.panel("ses_1", None) == PanelRead(
        WorkspaceLocation(PROJECT, "timer"),
        "feature",
        {"wiki": State("connected")},
        context,
        1000,
    )
