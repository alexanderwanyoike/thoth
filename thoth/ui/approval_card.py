"""The card an action outside the Action tier waits on (#150): what it is,
exactly, and the person's answer. What it shows and what an answer means
are decided in thoth/ui/approval_presenter.py."""

from collections.abc import Callable

from gi.repository import Gtk

from thoth.permissions import Answer
from thoth.ui.approval_presenter import ApprovalView, typed_reply
from thoth.ui.step_labels import exact_label, input_labels


class ApprovalCard(Gtk.Box):
    def __init__(self, view: ApprovalView, *, on_answer: Callable[[Answer, str], None]):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.add_css_class("harness-approval")
        self._on_answer = on_answer
        heading = Gtk.Label(label=view.question, xalign=0, wrap=True)
        heading.add_css_class("heading")
        self.append(heading)
        exact = exact_label(view.shown.asked)
        exact.add_css_class("monospace")
        exact.add_css_class("harness-approval-input")
        self.append(exact)
        for given in input_labels(view.shown):
            self.append(given)

        buttons = Gtk.Box(spacing=6)
        for choice in view.choices:
            button = Gtk.Button(label=choice.label)
            if choice.suggested:
                button.add_css_class("suggested-action")
            if choice.tooltip:
                button.set_tooltip_text(choice.tooltip)
            button.connect(
                "clicked", lambda _b, a=choice.answer: self._on_answer(a, "")
            )
            buttons.append(button)
        self.append(buttons)

        self.entry = Gtk.Entry(
            placeholder_text="Or tell Osiris what to do instead", hexpand=True
        )
        self.entry.connect("activate", lambda _e: self._reply())
        self.append(self.entry)

    def _reply(self) -> None:
        answered = typed_reply(self.entry.get_text())
        if answered is not None:
            self.entry.set_text("")
            self._on_answer(*answered)
