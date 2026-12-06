from thoth.conversations import AdminClosed, AdminOpened, FormResolved
from thoth.engine import FormAsked
from thoth.permissions import Asking
from thoth.way_in.admin_closed_form import (
    AdminClosedForm,
    decode_admin_closed,
    encode_admin_closed,
)
from thoth.way_in.admin_opened_form import (
    AdminOpenedForm,
    decode_admin_opened,
    encode_admin_opened,
)
from thoth.way_in.approval import ApprovalForm, decode_approval, encode_approval
from thoth.way_in.form import CardForm, decode_form, encode_form
from thoth.way_in.form_resolved_form import (
    FormResolvedForm,
    decode_form_resolved,
    encode_form_resolved,
)

type CardChange = Asking | FormAsked | AdminOpened | AdminClosed | FormResolved
type CardEventForm = (
    ApprovalForm | CardForm | AdminOpenedForm | AdminClosedForm | FormResolvedForm
)


def encode_card_event(event: CardChange) -> CardEventForm:
    if isinstance(event, Asking):
        return encode_approval(event)
    if isinstance(event, FormAsked):
        return encode_form(event)
    if isinstance(event, AdminOpened):
        return encode_admin_opened(event)
    if isinstance(event, AdminClosed):
        return encode_admin_closed(event)
    return encode_form_resolved(event)


def decode_card_event(form: CardEventForm) -> CardChange:
    if form["type"] == "approval":
        return decode_approval(form)
    if form["type"] == "form":
        return decode_form(form)
    if form["type"] == "admin_opened":
        return decode_admin_opened(form)
    if form["type"] == "admin_closed":
        return decode_admin_closed(form)
    return decode_form_resolved(form)
