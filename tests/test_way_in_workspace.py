from pathlib import Path
from types import SimpleNamespace

from thoth.conversations import WorkspaceLocation, WorkspaceReads

HOME = Path("/home/tester")
PROJECT = HOME / "Code" / "timer"


def test_workspace_location_uses_the_known_folder_or_the_draft() -> None:
    client = WorkspaceReads(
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
    from thoth.conversations import Conversation, LiveConversations, PanelRead
    from thoth.engine import ModelRef

    live = LiveConversations()
    model = ModelRef("provider", "model")
    conversation = Conversation()
    conversation.model = model
    live.keep("ses_1", conversation)
    context = ContextUse({"questions": 10}, used=100)
    client = WorkspaceReads(
        SimpleNamespace(
            home=HOME,
            folder=lambda _: PROJECT,
            conversation=live.get,
            runner=lambda: SimpleNamespace(capture=lambda *_: "feature"),
            connector_states=lambda _: {"wiki": State("connected")},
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


def test_canvas_lists_the_project_then_worked_programs_without_duplicates() -> None:
    from thoth.conversations import Conversation, LiveConversations
    from thoth.log import Change
    from thoth.programs import Installed, Program

    def program(name: str) -> Program:
        return Program(
            name, name, "", None, "", (), HOME / "Code" / name, Installed.NOT_INSTALLED
        )

    timer, prior, newer = (program(name) for name in ("timer", "prior", "newer"))
    live = LiveConversations()
    conversation = Conversation()
    conversation.asked("change things").changes = [
        Change("Change newer", None, "newer"),
        Change("Change prior", None, "prior"),
    ]
    live.keep("ses_1", conversation)
    catalog = SimpleNamespace(
        programs=lambda: [newer, timer, prior], files=lambda name: [Path(name + ".txt")]
    )
    client = WorkspaceReads(
        SimpleNamespace(
            home=HOME,
            folder=lambda _: PROJECT,
            conversation=live.get,
            catalog=lambda: catalog,
            worked=lambda _: ["prior", "timer", "missing"],
        )
    )
    assert client.canvas("ses_1", None) == [
        (timer, [Path("timer.txt")]),
        (prior, [Path("prior.txt")]),
        (newer, [Path("newer.txt")]),
    ]


def test_workspace_programs_delegates_to_its_catalog() -> None:
    calls = []
    expected = []

    def call(*given):
        calls.append(given)
        return expected

    catalog = SimpleNamespace(programs=call)
    client = WorkspaceReads(SimpleNamespace(catalog=lambda: catalog))
    assert client.programs() == expected
    assert calls == [()]


def test_workspace_files_delegates_to_its_catalog() -> None:
    calls = []
    expected = [Path("README.md")]

    def call(*given):
        calls.append(given)
        return expected

    catalog = SimpleNamespace(files=call)
    client = WorkspaceReads(SimpleNamespace(catalog=lambda: catalog))
    assert client.files("timer") == expected
    assert calls == [("timer",)]


def test_workspace_label_of_delegates_to_its_catalog() -> None:
    calls = []
    expected = "Timer"

    def call(*given):
        calls.append(given)
        return expected

    catalog = SimpleNamespace(label_of=call)
    client = WorkspaceReads(SimpleNamespace(catalog=lambda: catalog))
    assert client.label_of("timer") == expected
    assert calls == [("timer",)]


def test_the_window_the_engine_reports_wins_over_the_models() -> None:
    """An agent CLI says how big its window is; the model's details may not."""
    from thoth.context import ContextUse
    from thoth.conversations import Conversation, LiveConversations

    live = LiveConversations()
    live.keep("ses_1", Conversation())
    client = WorkspaceReads(
        SimpleNamespace(
            home=HOME,
            folder=lambda _: PROJECT,
            conversation=live.get,
            runner=lambda: SimpleNamespace(capture=lambda *_: "main"),
            connector_states=lambda _: {},
            contexts=lambda: SimpleNamespace(
                context_use=lambda _: ContextUse({}, 100, window=500)
            ),
            models=lambda: [],
            default_model=lambda: None,
        )
    )
    assert client.panel("ses_1", None).window == 500
