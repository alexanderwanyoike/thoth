"""A Skin carries shape and no colour (CONTEXT.md), so it works under any Theme."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from thoth.style import SKINS, VARIABLES

SKIN_DIR = Path(__file__).resolve().parent.parent / "apps" / "harness" / "skins"

# Colour literals a stylesheet could hide in: hex, functional notation, and the
# CSS named colours most likely to slip in.
LITERALS = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|oklch|oklab)\s*\("
    r"|\b(?:white|black|red|green|blue|gray|grey|silver|yellow|orange|purple)\b"
)
# Every class the drawer gives its widgets; each Skin has to say how they look.
CLASSES = (
    "harness-drawer",
    "harness-surface",
    "harness-header",
    "harness-question",
    "harness-answer",
    "harness-heading",
    "harness-code",
    "harness-code-header",
    "harness-quote",
    "harness-table",
    "harness-chip",
    "harness-meta",
    "harness-composer",
    "harness-attachment-tile",
    "harness-attachment-remove",
    "harness-question-picture",
    "harness-question-file",
    "harness-question-video",
    "harness-attachment-play",
    "harness-attachment-length",
    "harness-provider",
    "harness-key-form",
    "harness-code-form",
    "harness-provider-card",
    "harness-monogram",
    "harness-connected",
    "harness-program",
    "harness-canvas",
    "harness-path",
    "harness-sidebar",
    "harness-sidebar-heading",
    "harness-sidebar-conversation",
    "harness-unread",
    "harness-status",
    "harness-working",
    "harness-dot",
    "harness-doing",
    "harness-elapsed",
    "harness-activity",
    "harness-step",
    "harness-tasks",
    "harness-task",
    "harness-task-mark",
    "harness-step-detail",
    "harness-step-asked",
    "harness-step-input",
    "harness-step-note",
    "harness-added",
    "harness-removed",
    "harness-admin",
    "harness-admin-command",
    "harness-approval",
    "harness-approval-input",
    "harness-waiting",
)


def stylesheet(name: str) -> str:
    text = (SKIN_DIR / f"{name}.css").read_text()
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


@pytest.mark.parametrize("name", SKINS)
def test_every_skin_exists(name: str) -> None:
    assert (SKIN_DIR / f"{name}.css").is_file()


@pytest.mark.parametrize("name", SKINS)
def test_a_skin_names_no_colour_of_its_own(name: str) -> None:
    assert LITERALS.findall(stylesheet(name)) == []


@pytest.mark.parametrize("name", SKINS)
def test_a_skin_only_refers_to_colours_the_theme_provides(name: str) -> None:
    # @keyframes is an at-rule that names an animation, not a colour.
    used = set(re.findall(r"@(?!keyframes\b)([a-z_]+)", stylesheet(name)))
    assert used <= set(VARIABLES), used - set(VARIABLES)


@pytest.mark.parametrize("name", SKINS)
def test_a_skin_styles_every_part_of_the_drawer(name: str) -> None:
    text = stylesheet(name)
    missing = [c for c in CLASSES if f".{c}" not in text]
    assert missing == []


@pytest.mark.parametrize("name", SKINS)
def test_sidebar_status_uses_themes_colours_without_a_pill(name: str) -> None:
    text = stylesheet(name)
    for status, colour in (
        ("waiting", "warning"),
        ("working", "muted"),
        ("done", "accent"),
    ):
        assert f".harness-status.{status} {{ color: @harness_{colour}; }}" in text


@pytest.mark.parametrize("name", SKINS)
def test_sidebar_badges_have_a_ring_the_colour_of_the_sidebar(name: str) -> None:
    colour = {"studio": "bg", "bubbles": "glass", "transcript": "raised"}[name]
    rule = re.search(r"\.harness-status\.badge\s*\{([^}]*)\}", stylesheet(name))
    assert rule is not None
    assert f"box-shadow: 0 0 0 1px @harness_{colour}" in rule.group(1)


@pytest.mark.parametrize("name", SKINS)
def test_the_window_itself_is_transparent_so_the_surface_can_float(name: str) -> None:
    """The drawer's shape is its surface; the window around it must not paint, or
    the rounded corners show a square behind them."""
    rule = re.search(r"window\.harness-drawer[^{]*\{([^}]*)\}", stylesheet(name))
    assert rule is not None
    assert "transparent" in rule.group(1)
