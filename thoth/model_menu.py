"""What the model menu lists, in what order, and whose icon each model wears
(#222). The menu in thoth.ui only draws it."""

from __future__ import annotations

from dataclasses import dataclass, replace

from thoth.accounts import FEATURED, ModelInfo
from thoth.engine import ModelRef

#: Each maker by the families of models it makes, as the Engine names them.
#: A family is a maker's when it is the prefix or starts with it and a dash.
MAKERS = {
    "gpt": "openai",
    "nemotron": "nvidia",
    "deepseek": "deepseek",
    "glm": "zhipu",
    "mimo": "xiaomi",
    "claude": "anthropic",
}

#: The maker of every model a Provider offers, for the Providers whose models
#: the Engine lists without a family.
PROVIDER_MAKERS = {"claude-agent": "anthropic"}


def maker_of(family: str) -> str | None:
    """The maker of a family of models, or None where it is not known."""
    return next(
        (
            maker
            for prefix, maker in MAKERS.items()
            if family == prefix or family.startswith(f"{prefix}-")
        ),
        None,
    )


def maker_of_model(ref: ModelRef, family: str = "") -> str | None:
    """The maker of a model by its family, or else by its Provider."""
    return maker_of(family) or PROVIDER_MAKERS.get(ref.provider)


def in_menu_order(models: list[ModelInfo], in_use: ModelRef | None) -> list[ModelInfo]:
    """The model in use first, then the featured Providers' models, then the
    rest, each in the Engine's order."""
    rank = {provider: index for index, provider in enumerate(FEATURED)}
    return sorted(
        models,
        key=lambda m: (
            in_use is None or not m.matches(in_use),
            rank.get(m.ref.provider, len(FEATURED)),
        ),
    )


def narrowed(
    models: list[ModelInfo], query: str, providers: dict[str, str]
) -> list[ModelInfo]:
    """Those whose name, family or Provider starts with ``query``, then those
    containing it, as the composer picker narrows; ``providers`` names each
    Provider by its id."""
    wanted = query.lower()

    def words(m: ModelInfo) -> list[str]:
        provider = providers.get(m.ref.provider, m.ref.provider)
        return [m.name.lower(), m.family.lower(), provider.lower()]

    starts = [m for m in models if any(w.startswith(wanted) for w in words(m))]
    contains = [
        m for m in models if m not in starts and any(wanted in w for w in words(m))
    ]
    return starts + contains


@dataclass(frozen=True)
class KnownModels:
    """The models the accounts reach, and each Provider's name by its id."""

    models: tuple[ModelInfo, ...] = ()
    providers: tuple[tuple[str, str], ...] = ()

    def of(self, model: ModelRef) -> ModelInfo | None:
        """``model`` as listed, at any level, or None where it is not."""
        return next((m for m in self.models if m.matches(model)), None)


#: Levels whose Engine id does not read as a word once capitalised.
LEVEL_NAMES = {"xhigh": "Extra high"}


@dataclass(frozen=True)
class EffortChoice:
    """A stop on the effort slider: its level's name, and the model at that
    level."""

    name: str
    model: ModelRef
    chosen: bool = False


def effort_levels(
    in_use: ModelRef | None, known: KnownModels
) -> tuple[EffortChoice, ...]:
    """Default, then the levels of the model in use as the Engine lists them;
    none where it has none, or is not listed."""
    if in_use is None:
        return ()
    info = known.of(in_use)
    if info is None or not info.variants:
        return ()
    return tuple(
        EffortChoice(
            _level_name(level),
            in_use.at(level),
            chosen=level == in_use.variant,
        )
        for level in (None, *info.variants)
    )


@dataclass(frozen=True)
class EffortView:
    """What the effort panel shows, for a model with effort levels."""

    #: The model's name, under the level.
    model: str
    #: One stop on the slider per level, Default first.
    stops: tuple[EffortChoice, ...]
    #: The stop in use.
    chosen: int
    #: The model and level kept, which a stale level makes differ from the
    #: chosen stop's.
    in_use: ModelRef
    maker: str | None

    @property
    def level(self) -> str:
        return self.stops[self.chosen].name

    def nearest(self, value: float) -> int:
        """The stop nearest ``value`` on the slider."""
        return min(max(round(value), 0), len(self.stops) - 1)

    def kept_at(self, stop: int) -> EffortView:
        """This view once ``stop``'s level is chosen."""
        return replace(self, chosen=stop, in_use=self.stops[stop].model)

    def choice_at(self, stop: int) -> ModelRef | None:
        """The model at ``stop``'s level to choose, or None where it is kept."""
        model = self.stops[stop].model
        return None if model == self.in_use else model


def effort_view(in_use: ModelRef | None, known: KnownModels) -> EffortView | None:
    """None where the model in use has no levels."""
    stops = effort_levels(in_use, known)
    if in_use is None or not stops:
        return None
    chosen = next((index for index, stop in enumerate(stops) if stop.chosen), 0)
    face = button_face(in_use, known)
    return EffortView(face.name, stops, chosen, in_use, face.maker)


def _level_name(level: str | None) -> str:
    if level is None:
        return "Default"
    return LEVEL_NAMES.get(level, level.capitalize())


@dataclass(frozen=True)
class ButtonFace:
    """What the model button shows of the model in use."""

    name: str
    maker: str | None
    tooltip: str = "Model"
    #: A maker's mark, or a monogram where the maker is not known; none when
    #: no model is chosen.
    marked: bool = True
    #: The Provider's name, where another Provider offers the same model.
    provider: str = ""
    #: The effort level in use, as the effort panel names it; "" at Default.
    level: str = ""


def button_face(in_use: ModelRef | None, known: KnownModels) -> ButtonFace:
    """The model in use as its row in the menu names it; one the accounts no
    longer list, by its id alone."""
    if in_use is None:
        return ButtonFace("Default model", None, marked=False)
    provider = dict(known.providers).get(in_use.provider, in_use.provider)
    tooltip = f"{provider}, {in_use.model}"
    info = known.of(in_use)
    if info is None:
        return ButtonFace(in_use.model, maker_of_model(in_use), tooltip)
    listed = in_use.within(info.variants).variant
    level = _level_name(listed) if listed else ""
    shared = any(
        m.name == info.name and m.ref.provider != in_use.provider for m in known.models
    )
    return ButtonFace(
        info.name,
        maker_of_model(info.ref, info.family),
        tooltip,
        provider=provider if shared else "",
        level=level,
    )
