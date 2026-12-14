"""An answer's task list, each task marked by how far along it is."""

from gi.repository import Gtk, Pango

from thoth.engine import Progress, Task

#: Each task's progress as a style class, which each Skin draws as a mark.
TASK_CLASSES = {
    Progress.TO_DO: "to-do",
    Progress.UNDER_WAY: "under-way",
    Progress.DONE: "done",
    Progress.DROPPED: "dropped",
}


def task_list(tasks: list[Task]) -> Gtk.Widget:
    """The Engine's plan for the answer, each task marked by how far it got."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    box.add_css_class("harness-tasks")
    for task in tasks:
        row = Gtk.Box(spacing=8)
        row.add_css_class("harness-task")
        row.add_css_class(TASK_CLASSES[task.progress])
        row.set_tooltip_text(task.progress.value.capitalize())
        mark = Gtk.Box(valign=Gtk.Align.CENTER)
        mark.add_css_class("harness-task-mark")
        row.append(mark)
        row.append(
            Gtk.Label(
                label=task.text, xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR
            )
        )
        box.append(row)
    return box
