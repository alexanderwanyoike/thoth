"""An Agent CLI's form, read into the fields of a form card."""

from __future__ import annotations

from acp.schema import (
    ElicitationMultiSelectPropertySchema,
    ElicitationSchema,
    ElicitationStringPropertySchema,
    EnumOption,
    TitledMultiSelectItems,
)

from thoth.engine import Choice, FormField


def form_fields(message: str, schema: ElicitationSchema) -> tuple[FormField, ...]:
    """Each field asks its own question when it has one, else the form's."""
    if not schema.properties:
        raise TypeError(f"the form has no fields: {message}")
    return tuple(_field(key, message, part) for key, part in schema.properties.items())


def _field(key: str, message: str, part: object) -> FormField:
    match part:
        case ElicitationStringPropertySchema():
            plain = [EnumOption(const=value, title=value) for value in part.enum or []]
            options, several = part.one_of or plain, False
        case ElicitationMultiSelectPropertySchema(items=TitledMultiSelectItems()):
            options, several = part.items.any_of, True
        case _:
            raise TypeError(f"no form card field for {type(part).__name__}")
    return FormField(
        key,
        part.title or key,
        part.description or message,
        tuple(_choice(option) for option in options),
        several,
        custom=not options,
    )


def _choice(option: EnumOption) -> Choice:
    return Choice(option.const, option.title or option.const, option.description or "")
