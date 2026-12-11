"""FAL in the real Settings page, down to the file the tool server reads."""

from __future__ import annotations

from tests.gtk.conftest import now, texts
from tests.gtk.test_providers_page import FakeAccounts
from tests.test_harness import HOME
from thoth.media.adapters.key import fal_key
from thoth.media.adapters.limit_setting import daily_limit

from .test_drawer import drawer
from .test_side_by_side import app


def test_the_app_keeps_the_key_where_the_tool_server_reads_it() -> None:
    stand_in, _engine = app()

    media = stand_in.media_settings

    media.save_key("a-key")

    assert media.connected()
    assert fal_key(stand_in.files, HOME) == "a-key"

    media.remove_key()

    assert not media.connected()


def test_the_app_keeps_the_limit_where_the_tool_server_reads_it() -> None:
    stand_in, _engine = app()
    media = stand_in.media_settings
    assert media.limit() is None

    media.set_limit(30)
    assert daily_limit(stand_in.files, HOME) == 30

    media.set_limit(None)
    assert daily_limit(stand_in.files, HOME) is None


def test_settings_shows_the_media_section() -> None:
    window, _ = drawer()
    settings = window.app
    settings.accounts = FakeAccounts()
    settings.background = now
    settings.open_page = lambda _url: None
    settings.choose_default_model = lambda _model: None
    settings.set_auto_mode = lambda _on: None

    window.show_providers()

    assert "FAL" in texts(window)


def test_settings_controls_call_the_fake_client(monkeypatch) -> None:
    from types import SimpleNamespace

    from gi.repository import Gtk

    from tests.gtk.conftest import find
    from tests.gtk.test_media_section import Keys
    from tests.gtk.test_providers_page import CHATGPT, KEY
    from thoth.accounts import Provider
    from thoth.settings import Models
    from thoth.ui.media_section import MediaSection
    from thoth.ui.providers import ProvidersPage

    window, _ = drawer()
    app = window.app
    accounts = FakeAccounts(
        listed=[
            Provider("openai", "OpenAI", (CHATGPT,), False),
            Provider("opencode-go", "OpenCode Go", (KEY,), False),
        ]
    )
    media = Keys()
    app.client.accounts.backend = accounts
    app.client.accounts.media = SimpleNamespace(
        connected=media.connected,
        save_key=media.save,
        remove_key=media.remove,
        limit=media.limit,
        set_limit=media.set_limit,
    )
    app.background = now
    opened = []
    app.open_page = opened.append
    app.set_auto_mode = lambda _: None
    monkeypatch.setattr("thoth.ui.settings_page._later", lambda _, done: done())

    window.show_providers()
    page = find(window, ProvidersPage)
    find(page, Gtk.DropDown).set_selected(1)
    assert app.client.accounts.settings() == Models(accounts.models()[1].ref, None)
    find(page, Gtk.Button, "Sign in with ChatGPT").emit("clicked")
    assert accounts.started and opened
    find(page, Gtk.PasswordEntry).set_text("test-provider-key")
    find(page, Gtk.Button, "Save").emit("clicked")
    assert accounts.keys == [("opencode-go", "test-provider-key")]

    section = find(page, MediaSection)
    find(section, Gtk.PasswordEntry).set_text("test-media-key")
    find(section, Gtk.Button, "Save").emit("clicked")
    assert media.key == "test-media-key"
    find(section, Gtk.Switch).set_active(True)
    assert media.images is not None
