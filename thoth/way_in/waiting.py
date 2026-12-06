from typing import Literal, TypedDict


class WaitingForm(TypedDict):
    type: Literal["waiting"]
    message: str
    text: str
