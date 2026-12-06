from typing import Literal

from thoth.way_in.typed_form import TypedForm


class WaitingForm(TypedForm[Literal["waiting"]]):
    message: str
    text: str
