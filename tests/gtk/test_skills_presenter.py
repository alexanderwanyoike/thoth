"""What each row of the Skills tab says, decided without GTK (#154)."""

from __future__ import annotations

from thoth.skill_rules import SkillInfo
from thoth.ui.skills_presenter import SkillRow, skill_rows

REVIEW = SkillInfo("review", "review", "Reviews a change", "/skills/review.md", "x")
BARE = SkillInfo("bare", "bare", "", "/builtin/bare", "y")


def test_each_row_says_where_the_skill_came_from_and_what_it_does() -> None:
    rows = skill_rows(
        [REVIEW, BARE],
        origin=lambda path: "Built in" if path.startswith("/builtin") else "Yours",
        choice=lambda skill: {"review": "ask", "bare": "off"}[skill],
    )

    assert rows == [
        SkillRow("review", "review", "Yours · Reviews a change", "x", 1),
        SkillRow("bare", "bare", "Built in", "y", 2),
    ]
