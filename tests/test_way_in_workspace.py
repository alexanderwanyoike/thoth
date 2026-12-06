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
