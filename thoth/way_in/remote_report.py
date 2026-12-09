from typing import cast

from thoth.way_in.admin import AdminForm
from thoth.way_in.remote_admin import remote_admin_form
from thoth.way_in.rpc_message import Message

#: An admin card is known by having all of its fields, as a tool's own input may
#: also say "type": "admin".
ADMIN_FIELDS = frozenset(AdminForm.__annotations__) | {"type"}


def _hidden(value: object, now: float) -> object:
    """``value`` with every admin card in it, at any depth, as "Approve on
    the box": by the card's type, so a method added later cannot leak one."""
    if isinstance(value, dict):
        if value.get("type") == "admin" and value.keys() >= ADMIN_FIELDS:
            return remote_admin_form(cast(AdminForm, value)["expires_at"], now)
        return {key: _hidden(item, now) for key, item in value.items()}
    if isinstance(value, list):
        return [_hidden(item, now) for item in value]
    return value


def remote_result(_method: str, value: object, now: float) -> object:
    return _hidden(value, now)


def remote_notification(message: Message, now: float) -> Message:
    return cast(Message, _hidden(message, now))
