"""The Settings tabs read the skills where the Conversation on screen runs,
through the Engine's port as it is now."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from thoth.ui.settings_data import SettingsData


def host(directory: Path) -> SimpleNamespace:
    """The application as the Settings tabs read it; each Skill job records
    what it was asked for."""
    return SimpleNamespace(
        directory=directory,
        client=SimpleNamespace(
            skills=SimpleNamespace(
                skills=lambda where: [("client", where)],
                origin=lambda path, where: f"{path} from {where}",
            )
        ),
    )


def test_the_skills_are_read_from_the_client_for_the_conversation_folder() -> None:
    settings = host(Path("/home/tester/Code/timer"))
    data = SettingsData(settings)
    assert data.read_skills() == [("client", Path("/home/tester/Code/timer"))]


def test_a_skills_origin_is_told_from_where_the_conversation_runs() -> None:
    settings = SettingsData(host(Path("/home/tester/Code/timer")))
    assert settings.skill_origin("review") == "review from /home/tester/Code/timer"


def test_connector_states_are_read_from_the_client_for_the_folder() -> None:
    from thoth.connectors import State

    settings = host(Path("/home/tester/Code/timer"))
    asked = []
    settings.client.connectors = SimpleNamespace(
        states=lambda directory: asked.append(directory) or {"wiki": State("connected")}
    )
    assert SettingsData(settings).connector_states() == {"wiki": State("connected")}
    assert asked == [settings.directory]
