"""Settings says which Thoth is running, so a person can tell an update came."""

from __future__ import annotations

import thoth
from tests.gtk.conftest import now, texts
from tests.gtk.test_providers_page import FakeAccounts

from .test_drawer import drawer


def test_settings_shows_the_version() -> None:
    window, _ = drawer()
    settings = window.app
    settings.accounts = FakeAccounts()
    settings.background = now
    settings.open_page = lambda _url: None
    settings.choose_default_model = lambda _model: None
    settings.set_auto_mode = lambda _on: None

    window.show_providers()

    assert f"Version {thoth.__version__}" in texts(window)
