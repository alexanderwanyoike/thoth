"""The record of an answer's steps, each opening to its detail."""

from gi.repository import Gtk, Pango

from thoth.activity import Step, summary
from thoth.detail import Kind, Line, detail, folded
from thoth.ui.step_labels import exact_label, input_labels


def _record_expanded(record: ActivityRecord, _spec: object) -> None:
    if record.get_expanded():
        record.populate()


def _step_expanded(row: _StepRow, _spec: object) -> None:
    if row.get_expanded():
        row.ensure_detail()


class _StepRow(Gtk.Expander):
    """One step row whose detail widgets are built only once opened."""

    def __init__(self, step: Step) -> None:
        header = Gtk.Box(spacing=8)
        header.add_css_class("harness-step")
        if not step.allowed:
            header.add_css_class("refused")
        header.append(
            Gtk.Image(
                icon_name="object-select-symbolic"
                if step.allowed
                else "changes-prevent-symbolic"
            )
        )
        header.append(
            Gtk.Label(label=step.record, xalign=0, ellipsize=Pango.EllipsizeMode.END)
        )
        super().__init__(label_widget=header)
        self._step = step
        self._built = False
        self.connect("notify::expanded", _step_expanded)

    def ensure_detail(self) -> None:
        if not self._built:
            self.set_child(_step_detail(self._step))
            self._built = True

    def update_step(self, step: Step) -> None:
        self._step = step
        if self.get_expanded():
            self.set_child(_step_detail(step))
            self._built = True
        elif self._built:
            self.set_child(None)
            self._built = False


class ActivityRecord(Gtk.Expander):
    """Every step of an answer, folded away under it."""

    def __init__(self) -> None:
        super().__init__(visible=False)
        self.add_css_class("harness-activity")
        self._steps = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.set_child(self._steps)
        #: Steps waiting to be drawn once opened.
        self._pending: list[Step] = []
        #: Each step drawn so far, and its row.
        self._rows: list[tuple[Step, _StepRow]] = []
        self.connect("notify::expanded", _record_expanded)

    def show_steps(self, steps: list[Step]) -> None:
        """Keep the steps; rows are built only once the record is opened."""
        self._pending = list(steps)
        self.set_label(summary(steps))
        self.set_visible(bool(steps))
        if self.get_expanded():
            self.populate()

    def populate(self) -> None:
        """Draw any new or changed step rows once the record is expanded."""
        while len(self._rows) > len(self._pending):
            _, removed = self._rows.pop()
            self._steps.remove(removed)
        for index, step in enumerate(self._pending):
            if index == len(self._rows):
                row = _StepRow(step)
                self._steps.append(row)
                self._rows.append((step, row))
            elif self._rows[index][0] != step:
                row = self._rows[index][1]
                row.update_step(step)
                self._rows[index] = (step, row)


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
