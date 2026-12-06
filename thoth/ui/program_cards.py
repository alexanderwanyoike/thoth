"""A Program's card under the answer that made or changed it, and what its
Try, Install and Fix buttons do."""

from collections.abc import Callable

from gi.repository import Adw, Gtk, Pango

from thoth.programs import NoSuchProgram, PreparedProgram, Program
from thoth.ui.background import Background
from thoth.ui.program_card import ProgramCard
from thoth.ui.program_card_host import ProgramCardHost
from thoth.ui.program_card_view import card_view
from thoth.way_in import ProgramsClient


class ProgramCards:
    def __init__(
        self,
        jobs: ProgramsClient,
        *,
        host: ProgramCardHost,
        background: Background,
        ask: Callable[[str], None],
    ) -> None:
        self._jobs = jobs
        self._host = host
        self._background = background
        self._ask = ask

    def _found(self, name: str) -> Program | None:
        """The Program, or None once its folder is gone from ~/Code."""
        return next(
            (p for p in self._host.programs().programs() if p.name == name), None
        )

    def _label(self, name: str) -> str | None:
        """Its label, or None once its folder is gone from ~/Code."""
        try:
            return self._host.programs().label_of(name)
        except NoSuchProgram:
            return None

    def card(self, name: str) -> Gtk.Widget:
        found = self._found(name)
        if found is None:
            gone = Gtk.Label(
                label=f"{name} is no longer in ~/Code",
                xalign=0,
                wrap=True,
                wrap_mode=Pango.WrapMode.WORD_CHAR,
            )
            gone.add_css_class("harness-meta")
            return gone
        return ProgramCard(
            found,
            card_view(found.installed, self._jobs.state(name)),
            on_try=self.try_program,
            on_install=self.install_program,
            on_fix=self.fix_program,
        )

    def try_program(self, name: str) -> None:
        jobs = self._jobs
        self._background(
            lambda: jobs.try_program(name), lambda plan: self._launch(name, plan)
        )

    def _launch(self, name: str, plan: PreparedProgram | None) -> None:
        if plan is None:
            return
        problem: str | None = None
        try:
            self._host.launcher.launch(list(plan.argv), plan.folder)
        except Exception as error:
            problem = str(error)
        self._background(
            lambda: self._jobs.launched(name, plan.launch_id, problem), lambda _: None
        )

    def install_program(self, name: str) -> None:
        label = self._label(name)
        if label is None:
            return
        dialog = Adw.AlertDialog(
            heading=f"Install {label}?",
            body=(
                f"{label} will be in the applications menu and the launcher, "
                "and can be kept in the dock.\n\nPrograms are not confined yet: "
                "it runs as you, with everything you can reach."
            ),
        )
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("install", "Install")
        dialog.set_response_appearance("install", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_close_response("cancel")

        def chosen(_dialog: Adw.AlertDialog, response: str) -> None:
            if response == "install":
                jobs = self._jobs
                self._background(lambda: jobs.install(name), lambda _result: None)

        dialog.connect("response", chosen)
        dialog.present(self._host.window())

    def fix_program(self, name: str) -> None:
        label = self._label(name)
        if label is None:
            return
        request = self._jobs.fix(name, label)
        if request is not None:
            self._ask(request)
