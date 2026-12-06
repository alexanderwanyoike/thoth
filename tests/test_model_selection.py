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
    assert selection.keep_model(chosen) == Models(chosen, fallback)
    assert load_models(files, home) == Models(chosen, fallback)
    selection.use_model("ses_1", chosen)
    assert used == [("ses_1", chosen)]
