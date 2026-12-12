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
