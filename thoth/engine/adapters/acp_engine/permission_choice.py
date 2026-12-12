"""The Agent CLI's option that answers a permission request."""

from __future__ import annotations

from collections import Counter

from acp.schema import (
    AllowedOutcome,
    DeniedOutcome,
    PermissionOption,
    RequestPermissionResponse,
)

CANCELLED = RequestPermissionResponse(outcome=DeniedOutcome(outcome="cancelled"))

#: Each kind, then the kinds that stand for it when it is not offered.
_NEAREST = {
    "allow_once": ("allow_once",),
    "allow_always": ("allow_always", "allow_once"),
    "reject_once": ("reject_once", "reject_always"),
}


def taken(options: list[PermissionOption]) -> dict[str, str]:
    """Each kind the agent offers once, with its option. A kind offered more
    than once is not taken: Thoth cannot say which of them the person means."""
    kinds = Counter(option.kind for option in options)
    return {o.kind: o.option_id for o in options if kinds[o.kind] == 1}


def chosen(options: list[PermissionOption], kind: str) -> RequestPermissionResponse:
    """The option of that kind or, if the agent offers none, the nearest that
    grants no more; with neither, the request is cancelled, so the agent never
    waits."""
    offered = taken(options)
    option = next((offered[k] for k in _NEAREST[kind] if k in offered), None)
    if option is None:
        return CANCELLED
    return RequestPermissionResponse(
        outcome=AllowedOutcome(outcome="selected", option_id=option)
    )
