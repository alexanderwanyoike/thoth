from typing import Literal

from thoth.engine import Abilities
from thoth.way_in.typed_form import TypedForm


class AbilitiesForm(TypedForm[Literal["abilities"]]):
    go_back: bool
    take_back: bool


def encode_abilities(abilities: Abilities) -> AbilitiesForm:
    return {
        "type": "abilities",
        "go_back": abilities.go_back,
        "take_back": abilities.take_back,
    }


def decode_abilities(form: AbilitiesForm) -> Abilities:
    return Abilities(form["go_back"], form["take_back"])
