from typing import cast

from thoth.way_in.admin import AdminForm
from thoth.way_in.change import ChangeForm
from thoth.way_in.conversation import ConversationForm
from thoth.way_in.remote_admin import RemoteAdminForm, remote_admin_form
from thoth.way_in.rpc_message import Message
from thoth.way_in.turn import TurnForm


def _admin(form: AdminForm, now: float) -> RemoteAdminForm:
    return remote_admin_form(form["expires_at"], now)


def _turn(form: TurnForm, now: float) -> object:
    cards = form["cards"]
    admin = cards["admin"]
    if admin is None:
        return form
    return {**form, "cards": {**cards, "admin": _admin(admin, now)}}


def _conversation(value: object, now: float) -> object:
    if value is None:
        return None
    form = cast(ConversationForm, value)
    return {**form, "turns": [_turn(turn, now) for turn in form["turns"]]}


def remote_result(method: str, value: object, now: float) -> object:
    if method in ("history.conversation", "history.open_past"):
        return _conversation(value, now)
    if method == "screen.live":
        form = cast(Message, value)
        items = cast(dict[str, object], form["items"])
        return {
            **form,
            "items": {
                session: _conversation(talk, now) for session, talk in items.items()
            },
        }
    return value


def _change(form: ChangeForm, now: float) -> object:
    event = form["event"]
    if event["type"] == "admin_opened":
        return {**form, "event": {**event, "request": _admin(event["request"], now)}}
    return form


def remote_notification(message: Message, now: float) -> Message:
    method = message.get("method")
    if method not in ("Snapshot", "Changed"):
        return message
    params = cast(Message, message["params"])
    filtered = {**params, "snapshot": _conversation(params["snapshot"], now)}
    if method == "Changed":
        filtered["change"] = _change(cast(ChangeForm, params["change"]), now)
    return {**message, "params": filtered}
