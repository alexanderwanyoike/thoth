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
    settings.choose_model = lambda _model: None
    settings.set_auto_mode = lambda _on: None

    window.show_providers()

    assert "FAL" in texts(window)
