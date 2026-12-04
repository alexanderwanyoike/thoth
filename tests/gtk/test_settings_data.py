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
        harness=SimpleNamespace(directory=directory),
        skill_details="the Engine now",
        skill_jobs=SimpleNamespace(
            skills=lambda engine, where: [(engine, where)],
            origin=lambda path, where: f"{path} from {where}",
        ),
    )


def test_the_skills_are_read_where_the_conversation_runs_from_the_engine_now() -> None:
    """The Engine's port changes on each connect, after the tabs are built."""
    settings = host(Path("/home/tester/Code/timer"))
    data = SettingsData(settings)
    settings.skill_details = "the Engine after a reconnect"
    read = data.read_skills()
    assert read == [("the Engine after a reconnect", Path("/home/tester/Code/timer"))]


def test_a_skills_origin_is_told_from_where_the_conversation_runs() -> None:
    settings = SettingsData(host(Path("/home/tester/Code/timer")))
    assert settings.skill_origin("review") == "review from /home/tester/Code/timer"
