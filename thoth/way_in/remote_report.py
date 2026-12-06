from math import isfinite
from typing import cast

from thoth.way_in.remote_admin import remote_admin_form
from thoth.way_in.rpc_message import Message


def remote_report(message: Message, now: float) -> Message:
    return cast(Message, _remote_value(message, now))


def _remote_value(value: object, now: float) -> object:
    if isinstance(value, dict):
        if value.get("type") == "admin":
            expiry = value.get("expires_at")
            deadline = (
                expiry
                if isinstance(expiry, (int, float)) and isfinite(expiry)
                else None
            )
            return remote_admin_form(deadline, now)
        return {name: _remote_value(item, now) for name, item in value.items()}
    if isinstance(value, list):
        return [_remote_value(item, now) for item in value]
    return value
