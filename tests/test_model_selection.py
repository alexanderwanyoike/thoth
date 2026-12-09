from pathlib import Path

from osiris.platform import FakeFileSystem

from thoth.accounts import ModelSelection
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
    assert load_models(files, home).default == first
    release.set()
    a.join(timeout=3)
    b.join(timeout=3)

    assert used == [("ses_1", first), ("ses_2", second)]
    assert selection.settings() == load_models(files, home) == Models(second, None)
