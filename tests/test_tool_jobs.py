"""Skills and connectors are use cases in the tools module, with the Engine's
config, the person's skill files and the record of decisions behind
repository ports."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from thoth.connectors import Connector, State
from thoth.picker import Entry
from thoth.proposals import Proposal
from thoth.skill_rules import SkillInfo
from thoth.tools import ConnectorJobs, SkillJobs

HOME = Path("/home/tester")
REVIEW = Proposal("review", "Reviews a change", "Read the diff.")
HOME_PAGE = Entry("resource", "wiki://home", "Home", "wiki")
REVIEW_ENTRY = Entry("skill", "review", "review", "Reviews a change")
REPORT_ENTRY = Entry("skill", "report", "report", "Writes a report")


class Config:
    """The Engine's config in memory; a commented one cannot be changed."""

    def __init__(self, commented: bool = False) -> None:
        self.config: dict[str, Any] = {}
        self.commented = commented

    def read(self) -> dict[str, Any]:
        return self.config

    def edit(self, change: Callable[[dict[str, Any]], bool]) -> bool:
        """As the real config does, True whenever a plain one is read."""
        if self.commented:
            return False
        change(self.config)
        return True


class Shelf:
    def __init__(self) -> None:
        self.kept: list[Proposal] = []

    def keep(self, proposal: Proposal) -> None:
        self.kept.append(proposal)


class Decisions:
    def __init__(self) -> None:
        self.made: dict[str, bool] = {}

    def decided(self) -> dict[str, bool]:
        return dict(self.made)

    def record(self, name: str, *, kept: bool) -> None:
        self.made[name] = kept


class Details:
    def skill_details(self, directory: Path) -> list[SkillInfo]:
        return [SkillInfo("review", "review", "Reviews", str(directory), "")]


class Servers:
    def connector_states(self, directory: Path) -> dict[str, State]:
        return {
            "wiki": State("connected"),
            "notes": State("failed"),
            "osiris": State("connected"),
        }

    def resources(self, directory: Path) -> list[Entry]:
        return [HOME_PAGE]


class Offered:
    def skills(self, directory: Path) -> list[Entry]:
        return [REVIEW_ENTRY, REPORT_ENTRY]


def skills(config: Config | None = None) -> tuple[SkillJobs, Shelf, Decisions]:
    shelf, decisions = Shelf(), Decisions()
    return SkillJobs(config or Config(), shelf, decisions, HOME), shelf, decisions


def test_a_skill_with_no_rule_of_its_own_is_on() -> None:
    subject, _, _ = skills()

    assert subject.choice("review") == "on"


def test_a_skill_turned_off_is_kept_as_a_rule_in_the_engines_config() -> None:
    config = Config()
    subject, _, _ = skills(config)

    assert subject.choose("review", "off") is True
    assert subject.choice("review") == "off"


def test_a_commented_config_is_left_to_the_person() -> None:
    subject, _, _ = skills(Config(commented=True))

    assert subject.choose("review", "off") is False


def test_the_skills_come_from_the_engine_where_the_conversation_runs() -> None:
    subject, _, _ = skills()

    found = subject.skills(Details(), HOME / "Code" / "timer")

    assert [skill.path for skill in found] == [str(HOME / "Code" / "timer")]


def test_a_skill_in_the_persons_own_folder_is_theirs() -> None:
    subject, _, _ = skills()

    assert subject.origin(str(HOME / ".claude/skills/review/SKILL.md"), HOME) == "Yours"


def test_keeping_a_proposal_writes_it_among_the_persons_skills_and_records_it() -> None:
    subject, shelf, _ = skills()

    subject.keep(REVIEW)

    assert shelf.kept == [REVIEW]
    assert subject.decided("review") is True


def test_declining_a_proposal_writes_nothing_and_records_it() -> None:
    subject, shelf, _ = skills()

    subject.decline(REVIEW)

    assert shelf.kept == []
    assert subject.decided("review") is False


def test_a_proposal_not_decided_yet_has_no_decision() -> None:
    subject, _, _ = skills()

    assert subject.decided("review") is None


def test_a_connector_saved_is_read_back() -> None:
    subject = ConnectorJobs(Config())
    wiki = Connector("wiki", url="https://wiki.example/mcp")

    assert subject.save(wiki) is True
    assert subject.read() == [wiki]


def test_a_connector_removed_is_gone() -> None:
    subject = ConnectorJobs(Config())
    subject.save(Connector("wiki", url="https://wiki.example/mcp"))

    assert subject.remove("wiki") is True
    assert subject.read() == []


def test_the_states_shown_are_the_persons_servers_only() -> None:
    """The servers Osiris attaches for itself are not the person's."""
    states = ConnectorJobs(Config()).states(Servers(), HOME)

    assert list(states) == ["wiki", "notes"]


def test_the_picker_offers_no_skill_turned_off() -> None:
    subject, _, _ = skills()
    subject.choose("report", "off")

    assert subject.offered(Offered(), HOME) == [REVIEW_ENTRY]


def test_the_picker_offers_the_persons_working_servers_and_their_resources() -> None:
    offered = ConnectorJobs(Config()).offered(Servers(), HOME)

    assert offered == [Entry("connector", "wiki", "wiki", "MCP server"), HOME_PAGE]
