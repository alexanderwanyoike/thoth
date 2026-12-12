"""The dialog in which a person creates a Project. It draws what the
history presenter holds; the folder comes from a chooser it is given."""

from __future__ import annotations

from thoth.ui.new_project import new_project_dialog


def test_create_is_off_before_a_folder_is_chosen() -> None:
    dialog = new_project_dialog()

    assert not dialog.get_response_enabled("create")
