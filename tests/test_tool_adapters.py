"""The tools module's repositories on disk: the Engine's config, the
person's skill files, and the decisions in the Thoth log."""

import json
from pathlib import Path

from osiris.platform import FakeFileSystem

from thoth.engine_config import ENGINE_CONFIG
from thoth.log import LOG_FILE, HarnessLog
from thoth.proposals import Proposal, skill_file, skill_path
from thoth.tools.adapters.config_file import EngineConfigFile
from thoth.tools.adapters.log_decisions import LogDecisions
from thoth.tools.adapters.skill_shelf import FileSkillShelf

HOME = Path("/home/tester")
REVIEW = Proposal("review", "Reviews a change", "Read the diff.")


def test_the_engines_config_is_read_and_changed_in_the_home() -> None:
    files = FakeFileSystem()
    config = EngineConfigFile(files, HOME)

    assert config.read() == {}
    assert config.edit(lambda read: bool(read.update(shared=True) or True)) is True
    assert json.loads(files.read(HOME / ENGINE_CONFIG))["shared"] is True


def test_a_kept_skill_is_written_where_the_engine_finds_the_persons_own() -> None:
    files = FakeFileSystem()

    FileSkillShelf(files, HOME).keep(REVIEW)

    assert files.read(skill_path(HOME, REVIEW)) == skill_file(REVIEW)


def test_decisions_are_kept_in_the_thoth_log() -> None:
    log = HarnessLog(FakeFileSystem(), HOME / LOG_FILE)
    decisions = LogDecisions(log)

    decisions.record("review", kept=False)

    assert decisions.decided() == {"review": False}
    assert log.decided() == {"review": False}
