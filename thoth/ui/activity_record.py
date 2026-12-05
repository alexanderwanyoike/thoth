"""The record of an answer's steps, each opening to its detail."""

from gi.repository import Gtk, Pango

from thoth.activity import Step, summary
from thoth.detail import Kind, Line, detail, folded
from thoth.ui.step_labels import exact_label, input_labels


class ActivityRecord(Gtk.Expander):
    """Every step of an answer, folded away under it."""

    def __init__(self) -> None:
        super().__init__(visible=False)
        self.add_css_class("harness-activity")
        self._steps = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.set_child(self._steps)
        #: Each step drawn so far, and its row.
        self._rows: list[tuple[Step, Gtk.Expander]] = []

    def show_steps(self, steps: list[Step]) -> None:
        """New steps are added; a step whose result has since come is redrawn."""
        for index, step in enumerate(steps):
            if index == len(self._rows):
                row = self._row(step)
                self._steps.append(row)
                self._rows.append((step, row))
            elif self._rows[index][0] != step:
                row = self._rows[index][1]
                row.set_child(_step_detail(step))
                self._rows[index] = (step, row)
        self.set_label(summary(steps))
        self.set_visible(bool(steps))

    @staticmethod
    def _row(step: Step) -> Gtk.Expander:
        row = Gtk.Box(spacing=8)
        row.add_css_class("harness-step")
        if not step.allowed:
            row.add_css_class("refused")
        row.append(
            Gtk.Image(
                icon_name="object-select-symbolic"
                if step.allowed
                else "changes-prevent-symbolic"
            )
        )
        row.append(
            Gtk.Label(label=step.record, xalign=0, ellipsize=Pango.EllipsizeMode.END)
        )
        return Gtk.Expander(label_widget=row, child=_step_detail(step))


def _step_detail(step: Step) -> Gtk.Widget:
    """What a step asked for and what came back, as detail() decides it."""
    shown = detail(step)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    box.add_css_class("harness-step-detail")
    asked = exact_label(shown.asked)
    asked.add_css_class("harness-step-asked")
    if shown.kind is Kind.COMMAND:
        asked.add_css_class("monospace")
    box.append(asked)
    for given in input_labels(shown):
        box.append(given)
    if shown.note:
        note = Gtk.Label(label=shown.note, xalign=0, wrap=True)
        note.add_css_class("harness-step-note")
        box.append(note)
    lines = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    box.append(lines)
    kept, hidden = folded(shown.lines)
    for line in kept:
        lines.append(_line(line))
    if hidden:
        more = Gtk.Button(label=f"Show {hidden} more lines", halign=Gtk.Align.START)
        more.add_css_class("flat")

        def unfold(_button: Gtk.Button) -> None:
            for line in shown.lines[len(kept) :]:
                lines.append(_line(line))
            box.remove(more)

        more.connect("clicked", unfold)
        box.append(more)
    return box


#: How each mark of a diff reads, and the class a Skin colours it by.
MARKS = {"+": "harness-added", "-": "harness-removed"}


def _line(line: Line) -> Gtk.Label:
    marked = line.mark in MARKS
    label = Gtk.Label(
        label=f"{line.mark} {line.text}" if marked else line.text,
        xalign=0,
        selectable=True,
    )
    label.add_css_class("monospace")
    if marked:
        label.add_css_class(MARKS[line.mark])
    return label
