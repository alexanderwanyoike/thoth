from dataclasses import dataclass


@dataclass(frozen=True)
class FormSubmitting:
    session: str
    form: str
