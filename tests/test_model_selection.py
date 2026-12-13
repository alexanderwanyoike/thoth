from pathlib import Path

import pytest
from osiris.platform import FakeFileSystem

from thoth.accounts import ModelInfo, ModelSelection
from thoth.engine import ModelRef
from thoth.settings import Models, load_models


def test_model_selection_keeps_the_default_and_uses_it_in_the_named_conversation() -> (
    None
):
    files = FakeFileSystem()
    home = Path("/home/tester")
    fallback = ModelRef("provider", "fallback")
    chosen = ModelRef("provider", "chosen")
    used = []
    selection = ModelSelection(
        files,
        home,
        Models(None, fallback),
        lambda session, model: used.append((session, model)),
    )

    assert selection.settings() == Models(None, fallback)
    assert selection.choose_model("ses_1", chosen) == Models(chosen, fallback)
    assert load_models(files, home) == Models(chosen, fallback)
    assert used == [("ses_1", chosen)]


def test_two_model_choices_keep_the_saved_and_harness_defaults_in_order() -> None:
    from threading import Event, Thread

    files = FakeFileSystem()
    home = Path("/home/tester")
    first = ModelRef("provider", "first")
    second = ModelRef("provider", "second")
    first_using, release, second_started = Event(), Event(), Event()
    used = []

    def use(session, model):
        used.append((session, model))
        if model == first:
            first_using.set()
            assert release.wait(timeout=3)

    selection = ModelSelection(files, home, Models(None, None), use)

    def choose_second() -> None:
        second_started.set()
        selection.choose_model("ses_2", second)

    a = Thread(target=lambda: selection.choose_model("ses_1", first), daemon=True)
    b = Thread(target=choose_second, daemon=True)
    a.start()
    assert first_using.wait(timeout=3)
    b.start()
    assert second_started.wait(timeout=3)
    # Not kept until the Engine has switched to it.
    assert load_models(files, home).default is None
    release.set()
    a.join(timeout=3)
    b.join(timeout=3)

    assert used == [("ses_1", first), ("ses_2", second)]
    assert selection.settings() == load_models(files, home) == Models(second, None)


SOL = ModelRef("openai", "gpt-6.2-sol")
PICKLE = ModelRef("opencode", "big-pickle")
LISTED = [
    ModelInfo(SOL, "GPT-6.2 Sol", variants=("low", "high")),
    ModelInfo(PICKLE, "Big Pickle"),
]


@pytest.mark.parametrize(
    "saved",
    [
        # Dropped by the Provider since it was saved.
        SOL.at("xhigh"),
        # Written by hand into the settings file.
        SOL.at("High"),
        SOL.at("high, low"),
        # A model with no levels at all.
        PICKLE.at("high"),
    ],
)
def test_a_saved_level_the_model_does_not_list_is_dropped(saved: ModelRef) -> None:
    """Review of PR 197: so it never reaches the Engine, and the Engine need
    not read the model list before each new session."""
    files = FakeFileSystem()
    home = Path("/home/tester")
    used: list[tuple[str | None, ModelRef]] = []
    selection = ModelSelection(
        files, home, Models(saved, None), lambda *chosen: used.append(chosen)
    )

    selection.keep_listed(LISTED)

    assert load_models(files, home) == Models(saved.at(None), None)
    assert used == [(None, saved.at(None))]


def test_a_saved_level_the_model_lists_is_kept() -> None:
    files = FakeFileSystem()
    home = Path("/home/tester")
    used: list[tuple[str | None, ModelRef]] = []
    selection = ModelSelection(
        files, home, Models(SOL.at("high"), None), lambda *chosen: used.append(chosen)
    )

    selection.keep_listed(LISTED)

    assert selection.settings() == Models(SOL.at("high"), None)
    assert used == []


def test_a_level_is_kept_for_a_model_the_list_does_not_name() -> None:
    """An empty or partial list, before a Provider is signed in again, says
    nothing of the model's levels, and the saved choice is the person's."""
    files = FakeFileSystem()
    home = Path("/home/tester")
    used: list[tuple[str | None, ModelRef]] = []
    selection = ModelSelection(
        files, home, Models(SOL.at("high"), None), lambda *chosen: used.append(chosen)
    )

    selection.keep_listed([])

    assert used == []


def test_a_model_the_engine_could_not_switch_to_is_not_kept() -> None:
    """Review of PR 197: the default was saved before the switch, so a
    failed switch left new Conversations and the button on it."""
    files = FakeFileSystem()
    home = Path("/home/tester")
    before = Models(SOL.at("low"), PICKLE)

    def refused(_session: str | None, _model: ModelRef) -> None:
        raise OSError("refused")

    selection = ModelSelection(files, home, before, refused)

    with pytest.raises(OSError, match="refused"):
        selection.choose_model("ses_1", SOL.at("high"))

    assert selection.settings() == before
    assert load_models(files, home) != Models(SOL.at("high"), PICKLE)
