"""The choice beside a skill on the Skills tab."""

from gi.repository import Gtk

from thoth.ui.skills_presenter import CHOICES, SAID


class SkillPicker(Gtk.DropDown):
    """When the skill is used, of ``CHOICES``, for the skill ``skill``."""

    def __init__(self, skill: str, chosen: int) -> None:
        super().__init__(
            model=Gtk.StringList.new([SAID[c] for c in CHOICES]),
            valign=Gtk.Align.CENTER,
        )
        self.skill = skill
        self.set_selected(chosen)
