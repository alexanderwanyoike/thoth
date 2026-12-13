"""The Providers page: the person's accounts, and the Default model.

Which Providers exist and how to sign in to each comes from the Engine, behind
the Way in client; this page only draws them.
Calls to the Engine run through `background`, so the page never blocks the
main loop; `open_page` opens a sign-in page in the browser and `later` waits
before checking on a sign-in again. All three are passed in, so tests run the
page synchronously.
"""

from collections.abc import Callable
from typing import cast

from gi.repository import Gtk, Pango

from thoth.accounts import (
    FEATURED,
    ModelInfo,
    Provider,
    SignIn,
    SignInState,
)
from thoth.background import Background, Later
from thoth.ui.badge import badge
from thoth.ui.provider_parts import add_key, connected_chip, needs_sign_in_chip
from thoth.ui.setting_choices import SettingChoices
from thoth.way_in import AccountsClient

#: Logos Osiris ships (apps/harness/logos), as icon names.
LOGOS = {
    "openai": "osiris-provider-openai-symbolic",
    "claude-agent": "osiris-maker-anthropic-symbolic",
    "opencode": "osiris-provider-opencode-symbolic",
    "opencode-go": "osiris-provider-opencode-symbolic",
}


def _badge(provider: Provider) -> Gtk.Widget:
    return badge(LOGOS.get(provider.id), provider.name, 20)


def _in_page_order(providers: list[Provider]) -> list[Provider]:
    """The featured Providers, then those with an account, then the
    rest."""
    rank = {name: index for index, name in enumerate(FEATURED)}
    return sorted(
        providers, key=lambda p: (rank.get(p.id, len(FEATURED)), not p.has_account)
    )


_AS_THEY_ARE = SettingChoices()


def _model_picker() -> Gtk.DropDown:
    picker = Gtk.DropDown()
    factory = Gtk.SignalListItemFactory()

    def setup(_factory: Gtk.SignalListItemFactory, row: Gtk.ListItem) -> None:
        row.set_child(Gtk.Label(ellipsize=Pango.EllipsizeMode.END, xalign=0))

    def bind(_factory: Gtk.SignalListItemFactory, row: Gtk.ListItem) -> None:
        label = cast(Gtk.Label, row.get_child())
        name = cast(Gtk.StringObject, row.get_item()).get_string()
        label.set_text(name)
        label.set_tooltip_text(name)

    factory.connect("setup", setup)
    factory.connect("bind", bind)
    picker.set_list_factory(picker.get_factory())
    picker.set_factory(factory)
    return picker


class ProvidersPage(Gtk.Box):
    #: Seconds between checks on a sign-in in progress.
    POLL_SECONDS = 2

    def __init__(
        self,
        accounts: AccountsClient,
        background: Background,
        open_page: Callable[[str], None] = lambda _url: None,
        later: Later = lambda _seconds, _then: None,
        choices: SettingChoices = _AS_THEY_ARE,
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.add_css_class("harness-providers")
        self._accounts = accounts
        self._background = background
        self._open_page = open_page
        self._later = later
        self._list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._problem = Gtk.Label(xalign=0, wrap=True, visible=False)
        self._problem.add_css_class("harness-error")
        self._default = choices.default_model
        self._on_model_chosen = choices.on_default_model
        self._models: list[ModelInfo] = []
        self._picker_handler = 0
        self._picker = _model_picker()
        self._picker.add_css_class("harness-model-picker")
        model_line = Gtk.Box(spacing=8)
        model_line.append(Gtk.Label(label="Default model", xalign=0, hexpand=True))
        model_line.append(self._picker)
        allow_line = Gtk.Box(spacing=8)
        allow_text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        allow_text.append(Gtk.Label(label="Allow everything", xalign=0))
        warning = Gtk.Label(
            label="Allow everything Osiris asks for without a card, "
            "unless one of your rules denies it.",
            xalign=0,
            wrap=True,
        )
        warning.add_css_class("harness-meta")
        allow_text.append(warning)
        allow_switch = Gtk.Switch(active=choices.auto_mode, valign=Gtk.Align.CENTER)
        on_auto_mode = choices.on_auto_mode
        if on_auto_mode is not None:
            allow_switch.connect(
                "notify::active", lambda s, _p: on_auto_mode(s.get_active())
            )
        allow_line.append(allow_text)
        allow_line.append(allow_switch)
        self._search = Gtk.SearchEntry(placeholder_text="Search other providers")
        self._search.connect("changed", self._filter)
        self.append(model_line)
        self.append(allow_line)
        self.append(self._list)
        self.append(self._search)
        self.append(self._problem)
        self._others: list[tuple[str, Gtk.Widget]] = []
        self.reload()

    def reload(self) -> None:
        self._background(self._accounts.providers, self._show)
        self._background(self._accounts.models, self._show_models)

    def _show_models(self, models: list[ModelInfo]) -> None:
        self._models = models
        if self._picker_handler:
            self._picker.disconnect(self._picker_handler)
        self._picker.set_model(Gtk.StringList.new([m.name for m in models]))
        refs = [m.ref for m in models]
        if self._default in refs:
            self._picker.set_selected(refs.index(self._default))
        self._picker_handler = self._picker.connect("notify::selected", self._picked)

    def _picked(self, picker: Gtk.DropDown, _spec: object) -> None:
        index = picker.get_selected()
        if 0 <= index < len(self._models) and self._on_model_chosen:
            self._default = self._models[index].ref
            self._on_model_chosen(self._default)

    def _show(self, providers: list[Provider]) -> None:
        child = self._list.get_first_child()
        while child is not None:
            following = child.get_next_sibling()
            self._list.remove(child)
            child = following
        self._others = []
        for provider in _in_page_order(providers):
            section = self._section(provider)
            self._list.append(section)
            if provider.id not in FEATURED and not provider.has_account:
                self._others.append((provider.name.lower(), section))
        self._filter()

    def _section(self, provider: Provider) -> Gtk.Widget:
        section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        section.add_css_class("harness-provider-card")
        row = Gtk.Box(spacing=10)
        row.add_css_class("harness-provider")
        row.append(_badge(provider))
        row.append(Gtk.Label(label=provider.name, xalign=0, hexpand=True))
        section.append(row)
        if provider.has_account:
            chip = connected_chip if provider.connected else needs_sign_in_chip
            row.append(chip())
            pages = provider.sign_in_pages()
            if pages:
                row.append(self._sign_in_again_button(provider.id, pages[0].method))
        if provider.connected:
            return section
        if provider.needs_sign_in is not None:
            why = Gtk.Label(label=provider.needs_sign_in, xalign=0, wrap=True)
            why.add_css_class("harness-meta")
            section.append(why)
        else:
            for page in provider.sign_in_pages():
                section.append(
                    self._sign_in_button(provider.id, page.label, page.method)
                )
        if any(m.kind == "key" for m in provider.methods):
            add_key(
                section,
                lambda key: self._background(
                    lambda: self._accounts.connect_key(provider.id, key),
                    lambda _result: self.reload(),
                ),
            )
        return section

    def _filter(self, *_args: object) -> None:
        """Providers neither featured nor with an account stay out of the way
        until a search names them."""
        query = self._search.get_text().strip().lower()
        for name, section in self._others:
            section.set_visible(bool(query) and query in name)

    def _sign_in_button(self, provider: str, label: str, method_id: str) -> Gtk.Widget:
        button = Gtk.Button(label=label, halign=Gtk.Align.START)
        button.add_css_class("harness-sign-in")
        self._start_sign_in_on_click(button, provider, method_id)
        return button

    def _sign_in_again_button(self, provider: str, method_id: str) -> Gtk.Widget:
        button = Gtk.Button(label="Sign in again", valign=Gtk.Align.CENTER)
        button.add_css_class("flat")
        self._start_sign_in_on_click(button, provider, method_id)
        return button

    def _start_sign_in_on_click(
        self, button: Gtk.Button, provider: str, method_id: str
    ) -> None:
        button.connect(
            "clicked",
            lambda _b: self._background(
                lambda: self._accounts.start_sign_in(provider, method_id),
                self._signing_in,
            ),
        )

    def _signing_in(self, sign_in: SignIn) -> None:
        self._open_page(sign_in.url)
        if sign_in.needs_code:
            self._list.append(self._code_form(sign_in))
        else:
            self._later(self.POLL_SECONDS, lambda: self._check(sign_in))

    def _code_form(self, sign_in: SignIn) -> Gtk.Widget:
        instructions = Gtk.Label(label=sign_in.instructions, xalign=0, wrap=True)
        entry = Gtk.Entry(placeholder_text="Code", hexpand=True)
        finish = Gtk.Button(label="Finish")
        finish.connect(
            "clicked",
            lambda _b: self._background(
                lambda: self._accounts.finish_sign_in(
                    sign_in.provider, sign_in.attempt, entry.get_text().strip()
                ),
                lambda _result: self._check(sign_in),
            ),
        )
        line = Gtk.Box(spacing=6)
        line.append(entry)
        line.append(finish)
        form = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        form.add_css_class("harness-code-form")
        form.append(instructions)
        form.append(line)
        return form

    def _check(self, sign_in: SignIn) -> None:
        self._background(
            lambda: self._accounts.sign_in_state(sign_in.provider, sign_in.attempt),
            lambda state: self._checked(sign_in, state),
        )

    def _checked(self, sign_in: SignIn, state: SignInState) -> None:
        if state.status == "pending":
            self._later(self.POLL_SECONDS, lambda: self._check(sign_in))
            return
        problems = {
            "failed": state.message or "Signing in failed.",
            "expired": "The sign-in page expired. Try again.",
        }
        self._problem.set_text(problems.get(state.status, ""))
        self._problem.set_visible(state.status in problems)
        self.reload()
