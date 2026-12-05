"""The settings page: Models, MCP servers, Skills and what is Allowed, under
a Back button, with the version at the foot."""

from collections.abc import Callable
from typing import TYPE_CHECKING

from gi.repository import Adw, GLib, Gtk

from thoth import __version__
from thoth.ui.allowed_tab import AllowedTab
from thoth.ui.connector_sign_in import ConnectorSignIn
from thoth.ui.connectors_page import ConnectorsPage
from thoth.ui.media_section import MediaSection
from thoth.ui.providers import ProvidersPage
from thoth.ui.setting_choices import SettingChoices
from thoth.ui.skills_tab import SkillsTab
from thoth.where import project_name

if TYPE_CHECKING:
    # Only for the type checker: the application imports the window.
    from thoth.ui.app import Application


def _later(seconds: int, then: Callable[[], None]) -> None:
    def once() -> bool:
        then()
        # GLib.SOURCE_REMOVE: the timer runs once.
        return False

    GLib.timeout_add_seconds(seconds, once)


def settings_page(app: Application, *, on_back: Callable[[], None]) -> Gtk.Widget:
    # A button takes an icon or a label, not both; ButtonContent holds both.
    back = Gtk.Button(
        child=Adw.ButtonContent(icon_name="go-previous-symbolic", label="Back"),
        halign=Gtk.Align.START,
    )
    back.add_css_class("flat")
    back.connect("clicked", lambda _b: on_back())
    page = ProvidersPage(
        app.accounts,
        background=app.background,
        open_page=app.open_page,
        later=_later,
        choices=SettingChoices(
            default_model=app.models.default,
            on_default_model=app.choose_model,
            auto_mode=app.in_auto_mode,
            on_auto_mode=app.set_auto_mode,
        ),
    )
    page.append(
        MediaSection(
            app.media_settings.connected,
            app.media_settings.save_key,
            app.media_settings.remove_key,
            app.media_settings.limit,
            app.media_settings.set_limit,
        )
    )
    connectors = ConnectorsPage(
        app.connector_jobs,
        states=app.settings_data.connector_states,
        background=app.background,
        later=_later,
        sign_in=ConnectorSignIn(
            begin=app.accounts.connector_sign_in,
            state=lambda attempt: app.accounts.sign_in_state(
                attempt.provider, attempt.attempt
            ),
            open_page=app.open_page,
        ),
    )
    tabs = Adw.ViewStack(vhomogeneous=False)
    tabs.add_titled_with_icon(
        page, "providers", "Models", "preferences-system-symbolic"
    )
    tabs.add_titled_with_icon(
        connectors, "connectors", "MCP", "network-server-symbolic"
    )
    skills = SkillsTab(
        read=app.settings_data.read_skills,
        choice=app.skill_jobs.choice,
        choose=app.skill_jobs.choose,
        origin=app.settings_data.skill_origin,
        background=app.background,
    )
    tabs.add_titled_with_icon(
        skills, "skills", "Skills", "applications-science-symbolic"
    )
    allowed = AllowedTab(
        read=app.settings_data.read_saved_rules,
        remove=app.settings_data.remove_saved_rule,
        project_name=lambda path: project_name(path, app.home),
        background=app.background,
    )
    tabs.add_titled_with_icon(allowed, "allowed", "Allowed", "security-high-symbolic")
    switcher = Adw.InlineViewSwitcher(stack=tabs, halign=Gtk.Align.CENTER)
    holder = Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL,
        spacing=10,
        margin_start=16,
        margin_end=16,
        margin_top=8,
    )
    holder.append(back)
    holder.append(switcher)
    holder.append(tabs)
    version = Gtk.Label(label=f"Version {__version__}", margin_top=12, margin_bottom=12)
    version.add_css_class("harness-meta")
    holder.append(version)
    return holder
