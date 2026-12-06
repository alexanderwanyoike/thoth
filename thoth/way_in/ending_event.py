from thoth.engine import Failed, Finished, Stopped
from thoth.way_in.failed_form import FailedForm, decode_failed, encode_failed
from thoth.way_in.finished_form import FinishedForm, decode_finished, encode_finished
from thoth.way_in.stopped_form import StoppedForm, decode_stopped, encode_stopped

type EndingChange = Finished | Stopped | Failed
type EndingEventForm = FinishedForm | StoppedForm | FailedForm


def encode_ending(event: EndingChange) -> EndingEventForm:
    if isinstance(event, Finished):
        return encode_finished(event)
    if isinstance(event, Stopped):
        return encode_stopped(event)
    return encode_failed(event)


def decode_ending(form: EndingEventForm) -> EndingChange:
    if form["type"] == "finished":
        return decode_finished(form)
    if form["type"] == "stopped":
        return decode_stopped(form)
    return decode_failed(form)
