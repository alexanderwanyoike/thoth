"""Settings fits in Compact and Expanded mode when model names are long."""

from __future__ import annotations

import pytest
from gi.repository import Gtk

from tests.gtk.conftest import widgets
from tests.gtk.test_drawer import drawer, resized
from tests.gtk.test_providers_page import FakeAccounts
from thoth.accounts import ModelInfo
from thoth.engine import ModelRef

LONG_MODEL = "Claude Opus 4.5 with extended thinking and long context (Preview)"
TAB_NAMES = {"Models", "MCP", "Skills", "Allowed"}


class LongModelAccounts(FakeAccounts):
    def models(self) -> list[ModelInfo]:
        return [ModelInfo(ModelRef("anthropic", "claude-opus-preview"), LONG_MODEL)]


@pytest.mark.parametrize("width", [440, 1280])
def test_settings_fit_compact_and_expanded(width: int) -> None:
    window, _ = drawer()
    window.app.accounts = LongModelAccounts()
    window.app.open_page = lambda _url: None
    window.app.set_auto_mode = lambda _on: None

    window.show_providers()
    resized(window, width)

    settings = window.pages.get_visible_child()
    mapped = [widget for widget in widgets(settings) if widget.get_mapped()]
    tabs = {
        widget.get_text(): widget
        for widget in mapped
        if isinstance(widget, Gtk.Label) and widget.get_text() in TAB_NAMES
    }
    controls = [
        widget for widget in mapped if isinstance(widget, (Gtk.DropDown, Gtk.Switch))
    ]
    assert tabs.keys() == TAB_NAMES
    assert len(controls) == 3
    for widget in [*tabs.values(), *controls]:
        valid, bounds = widget.compute_bounds(settings)
        assert valid
        left = bounds.get_x()
        right = left + bounds.get_width()
        assert 0 <= left < right <= settings.get_width(), type(widget).__name__
    assert isinstance(settings, Gtk.ScrolledWindow)
    horizontal = settings.get_hadjustment()
    assert horizontal.get_upper() - horizontal.get_lower() <= horizontal.get_page_size()
    window.destroy()
