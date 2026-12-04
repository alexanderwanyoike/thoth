"""What each row of the Skills tab says, decided without GTK (#154). Where a
skill came from and how a choice is kept are decided in thoth/skill_rules.py."""

from collections.abc import Callable
from dataclasses import dataclass

from thoth.skill_rules import SkillInfo

#: The choices for a skill, in the order offered, and how each is said.
CHOICES = ["on", "ask", "off"]
SAID = {"on": "On", "ask": "Ask first", "off": "Off"}


@dataclass(frozen=True)
class SkillRow:
    id: str
    name: str
    #: Where it came from and what it does.
    about: str
    content: str
    #: The choice kept for it, as its place in CHOICES.
    chosen: int


def skill_rows(
    skills: list[SkillInfo],
    *,
    origin: Callable[[str], str],
    choice: Callable[[str], str],
) -> list[SkillRow]:
    """A row for each skill, with where it came from and the choice kept."""
    return [
        SkillRow(
            skill.id,
            skill.name,
            " · ".join(filter(None, (origin(skill.path), skill.description))),
            skill.content,
            CHOICES.index(choice(skill.id)),
        )
        for skill in skills
    ]
