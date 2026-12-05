"""The card under an answer that built or changed a Program.

Try and Install are the person's actions, never the Harness's; what each does
is a use case in thoth.programs, where it is tested. A failed build is shown here and
goes back to the Harness only when the person asks.
"""

from collections.abc import Callable, Iterator

from gi.repository import Gtk, Pango

from thoth.programs import Program
from thoth.ui.program_card_view import ProgramCardView


class ProgramCard(Gtk.Box):
    def __init__(
        self,
        program: Program,
        view: ProgramCardView,
        *,
        on_try: Callable[[str], None],
        on_install: Callable[[str], None],
        on_fix: Callable[[str], None],
    ):
        super().__init__(
            orientation=Gtk.Orientation.VERTICAL, spacing=6, halign=Gtk.Align.START
        )
        self.add_css_class("harness-program")
        name = program.name
        heading = Gtk.Box(spacing=10)
        if program.icon_file is not None:
            icon = Gtk.Image(file=str(program.icon_file))
        else:
            icon = Gtk.Image(icon_name=program.icon_name)
        icon.set_pixel_size(32)
        heading.append(icon)
        title = Gtk.Label(
            label=program.label,
            xalign=0,
            wrap=True,
            wrap_mode=Pango.WrapMode.WORD_CHAR,
        )
        title.add_css_class("heading")
        heading.append(title)
        self.append(heading)
        about = Gtk.Label(
            label=program.description,
            xalign=0,
            wrap=True,
            wrap_mode=Pango.WrapMode.WORD_CHAR,
        )
        about.add_css_class("harness-meta")
        self.append(about)

        actions = Gtk.Box(spacing=6)
        try_it = Gtk.Button(label="Try")
        try_it.connect("clicked", lambda _b: on_try(name))
        actions.append(try_it)
        if view.install is None:
            actions.append(Gtk.Label(label="Installed"))
        else:
            install = Gtk.Button(label=view.install)
            install.add_css_class("suggested-action")
            install.connect("clicked", lambda _b: on_install(name))
            actions.append(install)
        if not view.actions_on:
            for button in (
                child for child in _children(actions) if isinstance(child, Gtk.Button)
            ):
                button.set_sensitive(False)
        if view.busy is not None:
            actions.append(Gtk.Label(label=view.busy))
        self.append(actions)

        problem = view.problem
        if problem is not None:
            shown = Gtk.Label(
                label=problem,
                xalign=0,
                wrap=True,
                selectable=True,
                wrap_mode=Pango.WrapMode.WORD_CHAR,
            )
            shown.add_css_class("harness-error")
            shown.add_css_class("monospace")
            self.append(shown)
            fix = Gtk.Button(label="Fix it", halign=Gtk.Align.START)
            fix.connect("clicked", lambda _b: on_fix(name))
            self.append(fix)


def _children(box: Gtk.Widget) -> Iterator[Gtk.Widget]:
    child = box.get_first_child()
    while child is not None:
        yield child
        child = child.get_next_sibling()
