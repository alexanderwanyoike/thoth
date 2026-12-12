import pytest
from acp.schema import ElicitationSchema

from thoth.engine import Choice, FormField
from thoth.engine.adapters.acp_engine.forms import form_fields


def _fields(properties: dict[str, object]) -> tuple[FormField, ...]:
    schema = ElicitationSchema.model_validate(
        {"type": "object", "properties": properties}
    )
    return form_fields("Which?", schema)


def test_a_question_with_several_answers_takes_several() -> None:
    fields = _fields(
        {
            "question_0": {
                "type": "array",
                "title": "Sides",
                "description": "Which sides?",
                "items": {"anyOf": [{"const": "North", "title": "North"}]},
            }
        }
    )
    assert fields == (
        FormField(
            "question_0", "Sides", "Which sides?", (Choice("North", "North"),), True
        ),
    )


def test_a_field_with_no_choices_is_typed() -> None:
    fields = _fields(
        {
            "question_0_custom": {
                "type": "string",
                "title": "Other",
                "description": "Type your own answer.",
            }
        }
    )
    assert fields == (
        FormField("question_0_custom", "Other", "Type your own answer.", custom=True),
    )


def test_a_field_the_card_cannot_draw_is_refused() -> None:
    with pytest.raises(TypeError, match="no form card field"):
        _fields({"age": {"type": "integer", "title": "Age"}})
