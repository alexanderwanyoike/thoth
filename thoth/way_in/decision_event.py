from thoth.permissions import Allowed, Refused
from thoth.way_in.allowed_form import AllowedForm, decode_allowed, encode_allowed
from thoth.way_in.refused_form import RefusedForm, decode_refused, encode_refused

type DecisionChange = Allowed | Refused
type DecisionEventForm = AllowedForm | RefusedForm


def encode_decision(event: DecisionChange) -> DecisionEventForm:
    if isinstance(event, Allowed):
        return encode_allowed(event)
    return encode_refused(event)


def decode_decision(form: DecisionEventForm) -> DecisionChange:
    if form["type"] == "allowed":
        return decode_allowed(form)
    return decode_refused(form)
