from dataclasses import dataclass

from thoth.engine import FormAsked


@dataclass(frozen=True)
class FormResolved:
    form: FormAsked
    why: str | None

    @property
    def session(self) -> str:
        return self.form.session
