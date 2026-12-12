"""An Agent CLI's form, read into the fields of a form card."""

from __future__ import annotations

from acp.schema import ElicitationSchema, ElicitationStringPropertySchema

from thoth.engine import Choice, FormField


def form_fields(message: str, schema: ElicitationSchema) -> tuple[FormField, ...]:
    """Each field asks its own question when it has one, else the form's."""
    return tuple(
        _field(key, message, part) for key, part in (schema.properties or {}).items()
    )


def _field(key: str, message: str, part: object) -> FormField:
    assert isinstance(part, ElicitationStringPropertySchema)
    return FormField(
        key,
        part.title or key,
        part.description or message,
        tuple(
            Choice(option.const, option.title or option.const, option.description or "")
            for option in part.one_of or ()
        ),
    )
