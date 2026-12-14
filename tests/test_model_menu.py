"""What the model menu lists, in what order, and whose icon each model wears
(#222); the menu itself only draws it."""

from __future__ import annotations

import pytest

from thoth.accounts import ModelInfo
from thoth.engine import ModelRef
from thoth.model_menu import (
    EffortChoice,
    KnownModels,
    button_face,
    effort_levels,
    effort_view,
    in_menu_order,
    maker_of,
    narrowed,
)


def model(provider: str, name: str, family: str = "") -> ModelInfo:
    return ModelInfo(ModelRef(provider, name.lower()), name, family=family)


PICKLE = model("opencode", "Big Pickle")
GROK = model("openrouter", "Grok")
FLINT = model("opencode-go", "Flint")
TERRA = model("openai", "GPT-6.1 Terra", "gpt-6.1")
SOL = model("openai", "GPT-6 Sol", "gpt-6")


def test_a_family_is_known_by_its_makers_name() -> None:
    assert maker_of("gpt-6.1") == "openai"
    assert maker_of("gpt-6.1-codex") == "openai"
    assert maker_of("nemotron") == "nvidia"
    assert maker_of("deepseek-v4") == "deepseek"
    assert maker_of("glm-5") == "zhipu"
    assert maker_of("mimo") == "xiaomi"
    assert maker_of("claude-haiku") == "anthropic"


def test_a_family_with_no_known_maker_has_none() -> None:
    assert maker_of("big-pickle") is None
    assert maker_of("") is None
    # A prefix of a word is not the word: "gptx" is no GPT.
    assert maker_of("gptx") is None


def test_the_model_in_use_comes_first_then_the_featured_providers_then_the_rest() -> (
    None
):
    """The rest keep the Engine's order (ADR 0015 features OpenAI and
    OpenCode Go)."""
    engine_order = [PICKLE, GROK, FLINT, TERRA, SOL]
    assert in_menu_order(engine_order, SOL.ref) == [SOL, TERRA, FLINT, PICKLE, GROK]


def test_the_model_in_use_comes_first_at_any_effort_level() -> None:
    assert in_menu_order([PICKLE, TERRA, SOL], SOL.ref.at("high"))[0] == SOL


def test_with_no_model_in_use_the_featured_providers_come_first() -> None:
    assert in_menu_order([PICKLE, TERRA], None) == [TERRA, PICKLE]


PROVIDERS = {
    "openai": "OpenAI",
    "opencode": "OpenCode Zen",
    "opencode-go": "OpenCode Go",
}


def test_typing_narrows_the_models_by_name_family_or_provider() -> None:
    models = [PICKLE, FLINT, TERRA, SOL]
    assert narrowed(models, "sol", PROVIDERS) == [SOL]
    assert narrowed(models, "GPT-6.1", PROVIDERS) == [TERRA]
    assert narrowed(models, "openai", PROVIDERS) == [TERRA, SOL]
    assert narrowed(models, "go", PROVIDERS) == [FLINT]


def test_a_model_starting_with_what_was_typed_comes_before_one_containing_it() -> None:
    assert narrowed([PICKLE, FLINT], "pick", PROVIDERS) == [PICKLE]
    assert narrowed([SOL, PICKLE], "pi", {}) == [PICKLE]
    assert narrowed([TERRA, model("x", "Terrapin")], "terr", {}) == [
        model("x", "Terrapin"),
        TERRA,
    ]


def test_with_nothing_typed_every_model_is_listed() -> None:
    assert narrowed([PICKLE, SOL], "", PROVIDERS) == [PICKLE, SOL]


def test_the_model_button_names_the_model_in_use_as_its_menu_row_does() -> None:
    """Its name in the maker's own casing and its maker, not the ids."""
    in_use = ModelRef("openai", "gpt-6.2-sol")
    sol = ModelInfo(in_use, "GPT-6.2 Sol", family="gpt-6.2")
    face = button_face(in_use, KnownModels((PICKLE, sol)))
    assert face.name == "GPT-6.2 Sol"
    assert face.maker == "openai"


def test_a_model_not_in_the_list_shows_its_id_without_the_provider() -> None:
    """A signed-out Provider's model is still readable, not blank."""
    face = button_face(ModelRef("openai", "gpt-6.2-sol"), KnownModels((PICKLE,)))
    assert face.name == "gpt-6.2-sol"
    assert face.maker is None


def test_a_claude_agent_model_without_a_family_is_anthropics() -> None:
    """The Engine gives most of them no family, and ids such as "opus"."""
    opus = ModelRef("claude-agent", "opus")
    listed = KnownModels((ModelInfo(opus, "Opus 5.5"),))
    assert button_face(opus, listed).maker == "anthropic"
    # Before the accounts answer, or once signed out, nothing is listed.
    assert button_face(opus, KnownModels()).maker == "anthropic"


def test_with_no_model_chosen_the_button_says_default_model() -> None:
    face = button_face(None, KnownModels((PICKLE,)))
    assert face.name == "Default model"
    # No maker to show, and no Provider: not a monogram as if it were one.
    assert not face.marked
    assert face.tooltip == "Model"


def test_the_model_buttons_tooltip_gives_the_provider_and_the_id() -> None:
    in_use = ModelRef("openai", "gpt-6.2-sol")
    sol = ModelInfo(in_use, "GPT-6.2 Sol", family="gpt-6.2")
    known = KnownModels((sol,), tuple(PROVIDERS.items()))
    assert button_face(in_use, known).tooltip == "OpenAI, gpt-6.2-sol"
    # A Provider the accounts do not name is shown by its id.
    unnamed = button_face(ModelRef("x", "y"), KnownModels((), tuple(PROVIDERS.items())))
    assert unnamed.tooltip == "x, y"


def test_the_provider_shows_only_when_another_provider_offers_the_model() -> None:
    """The card: the Provider's name shows only when the same model is
    offered by more than one Provider."""
    in_use = ModelRef("openai", "gpt-6.2-sol")
    sol = ModelInfo(in_use, "GPT-6.2 Sol", family="gpt-6.2")
    names = (("openai", "OpenAI"), ("openrouter", "OpenRouter"))
    assert button_face(in_use, KnownModels((sol, PICKLE), names)).provider == ""
    # A routing Provider prefixes the maker's id; the rows' names agree.
    routed = ModelInfo(ModelRef("openrouter", "openai/gpt-6.2-sol"), "GPT-6.2 Sol")
    both = KnownModels((sol, routed), names)
    assert button_face(in_use, both).provider == "OpenAI"


def test_the_model_button_names_the_effort_level_after_the_model() -> None:
    """The owner's design: the name, then the level apart in a quieter tone,
    by the name the effort panel gives it; nothing for Default."""
    sol = ModelInfo(
        ModelRef("openai", "gpt-6.2-sol"),
        "GPT-6.2 Sol",
        family="gpt-6.2",
        variants=("low", "high"),
    )
    face = button_face(ModelRef("openai", "gpt-6.2-sol", "high"), KnownModels((sol,)))
    assert face.name == "GPT-6.2 Sol"
    assert face.level == "High"
    assert face.maker == "openai"
    assert button_face(sol.ref, KnownModels((sol,))).level == ""


LEVELLED = ModelInfo(
    ModelRef("openai", "gpt-6.2-sol"),
    "GPT-6.2 Sol",
    family="gpt-6.2",
    variants=("none", "low", "high"),
)


def test_a_model_with_effort_levels_offers_them_with_its_default_chosen() -> None:
    """opencode marks no level as the default: leaving it out is the default."""
    levels = effort_levels(LEVELLED.ref, KnownModels((PICKLE, LEVELLED)))
    assert levels == (
        EffortChoice("Default", LEVELLED.ref, chosen=True),
        EffortChoice("None", LEVELLED.ref.at("none")),
        EffortChoice("Low", LEVELLED.ref.at("low")),
        EffortChoice("High", LEVELLED.ref.at("high")),
    )


def test_a_model_with_no_effort_levels_offers_none() -> None:
    """Nor does a model the accounts no longer list, or no model at all."""
    known = KnownModels((PICKLE, LEVELLED))
    assert effort_levels(PICKLE.ref, known) == ()
    assert effort_levels(ModelRef("openai", "gpt-5"), known) == ()
    assert effort_levels(None, known) == ()


def test_the_level_in_use_is_the_one_chosen() -> None:
    levels = effort_levels(LEVELLED.ref.at("low"), KnownModels((LEVELLED,)))
    assert [level.model.variant for level in levels if level.chosen] == ["low"]


def test_xhigh_is_offered_as_extra_high() -> None:
    """opencode names OpenAI's highest level xhigh; the menu spells it out."""
    sol = ModelInfo(LEVELLED.ref, "GPT-6.2 Sol", variants=("high", "xhigh"))
    levels = effort_levels(sol.ref, KnownModels((sol,)))
    assert [level.name for level in levels] == ["Default", "High", "Extra high"]


def test_the_button_names_xhigh_as_the_effort_panel_does() -> None:
    sol = ModelInfo(LEVELLED.ref, "GPT-6.2 Sol", variants=("high", "xhigh"))
    face = button_face(sol.ref.at("xhigh"), KnownModels((sol,)))
    assert face.level == "Extra high"


def test_the_effort_panel_has_a_stop_per_level_with_the_one_in_use_chosen() -> None:
    """The owner's design: the level in the accent over the model's name,
    and a slider with one stop per level, Default first."""
    panel = effort_view(LEVELLED.ref.at("high"), KnownModels((LEVELLED,)))
    assert panel is not None
    assert [stop.name for stop in panel.stops] == ["Default", "None", "Low", "High"]
    assert panel.chosen == 3
    assert panel.level == "High"
    assert panel.model == "GPT-6.2 Sol"


def test_a_model_with_no_levels_has_no_effort_panel() -> None:
    """Its button opens the model list, as before."""
    assert effort_view(PICKLE.ref, KnownModels((PICKLE, LEVELLED))) is None


def test_a_level_the_model_no_longer_offers_sits_at_default() -> None:
    """A level saved in the settings may outlive the Provider's list."""
    panel = effort_view(LEVELLED.ref.at("max"), KnownModels((LEVELLED,)))
    assert panel is not None
    assert panel.chosen == 0


@pytest.mark.parametrize(
    "in_use",
    [
        # A level the Provider dropped since it was saved.
        LEVELLED.ref.at("xhigh"),
        # A model with no levels.
        PICKLE.ref.at("high"),
        # A model the accounts no longer list.
        ModelRef("openai", "gpt-5", "high"),
    ],
)
def test_the_button_names_only_a_level_the_model_lists(in_use: ModelRef) -> None:
    """Review of PR 197: as the Engine adapter sends it, any other level is
    the default, which the button does not name."""
    assert button_face(in_use, KnownModels((PICKLE, LEVELLED))).level == ""


def test_settling_on_another_stop_chooses_its_level() -> None:
    panel = effort_view(LEVELLED.ref.at("high"), KnownModels((LEVELLED,)))
    assert panel is not None
    assert panel.choice_at(1) == LEVELLED.ref.at("none")
    assert panel.choice_at(0) == LEVELLED.ref


def test_settling_on_the_stop_in_use_chooses_nothing() -> None:
    """Review of PR 197: a level is chosen once, when it changes."""
    panel = effort_view(LEVELLED.ref.at("high"), KnownModels((LEVELLED,)))
    assert panel is not None
    assert panel.choice_at(3) is None


def test_default_clears_a_level_the_model_no_longer_offers() -> None:
    """Review of PR 197: the stale level sits at Default's stop, yet is still
    the one kept, so Default there chooses the model with no level."""
    panel = effort_view(LEVELLED.ref.at("max"), KnownModels((LEVELLED,)))
    assert panel is not None
    assert panel.choice_at(0) == LEVELLED.ref


@pytest.mark.parametrize(
    ("value", "stop"), [(1.8, 2), (1.2, 1), (-0.4, 0), (3.6, 3), (9.0, 3)]
)
def test_the_slider_rests_on_the_stop_nearest_it(value: float, stop: int) -> None:
    """Past either end too, where a scroll can carry it."""
    panel = effort_view(LEVELLED.ref, KnownModels((LEVELLED,)))
    assert panel is not None
    assert panel.nearest(value) == stop


def test_once_a_stop_is_chosen_it_is_the_one_in_use() -> None:
    """So letting go on it again chooses nothing."""
    panel = effort_view(LEVELLED.ref, KnownModels((LEVELLED,)))
    assert panel is not None
    chosen = panel.kept_at(2)
    assert (chosen.chosen, chosen.level) == (2, "Low")
    assert chosen.choice_at(2) is None
    assert chosen.choice_at(0) == LEVELLED.ref
