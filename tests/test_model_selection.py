from pathlib import Path

from osiris.platform import FakeFileSystem

from thoth.accounts import ModelSelection
from thoth.engine import ModelRef
from thoth.settings import MODELS_FILE, Models, load_models


def test_a_default_model_is_kept_and_used_by_no_conversation() -> None:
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
    assert selection.choose_model(None, chosen) == Models(chosen, fallback)
    assert load_models(files, home) == Models(chosen, fallback)
    assert used == []


def test_a_model_chosen_in_a_conversation_leaves_the_default_model() -> None:
    files = FakeFileSystem()
    home = Path("/home/tester")
    default = ModelRef("provider", "default")
    chosen = ModelRef("provider", "chosen")
    used = []
    selection = ModelSelection(
        files,
        home,
        Models(default, None),
        lambda session, model: used.append((session, model)),
    )

    assert selection.choose_model("ses_1", chosen) == Models(default, None)
    assert not files.exists(home / MODELS_FILE)
    assert used == [("ses_1", chosen)]


def test_two_default_model_choices_are_saved_in_order() -> None:
    from threading import Event, Thread

    first = ModelRef("provider", "first")
    second = ModelRef("provider", "second")
    first_saving, release, second_started = Event(), Event(), Event()

    class SlowFiles(FakeFileSystem):
        def write(self, path: Path, text: str) -> None:
            super().write(path, text)
            if "first" in text:
                first_saving.set()
                assert release.wait(timeout=3)

    files = SlowFiles()
    home = Path("/home/tester")
    selection = ModelSelection(files, home, Models(None, None), lambda *_: None)

    def choose_second() -> None:
        second_started.set()
        selection.choose_model(None, second)

    a = Thread(target=lambda: selection.choose_model(None, first), daemon=True)
    b = Thread(target=choose_second, daemon=True)
    a.start()
    assert first_saving.wait(timeout=3)
    b.start()
    assert second_started.wait(timeout=3)
    assert load_models(files, home).default == first
    release.set()
    a.join(timeout=3)
    b.join(timeout=3)

    assert selection.settings() == load_models(files, home) == Models(second, None)
