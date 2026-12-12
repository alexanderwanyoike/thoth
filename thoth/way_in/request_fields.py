"""What a tool request and its approval card both carry on the wire."""

from typing import Protocol, TypedDict


class Request(Protocol):
    @property
    def session(self) -> str: ...
    @property
    def request(self) -> str: ...
    @property
    def action(self) -> str: ...
    @property
    def resources(self) -> tuple[str, ...]: ...
    @property
    def call(self) -> str: ...
    @property
    def patterns(self) -> tuple[str, ...]: ...
    @property
    def always(self) -> bool: ...


class RequestFields(TypedDict):
    session: str
    request: str
    action: str
    resources: list[str]
    call: str
    patterns: list[str]
    always: bool


type RequestArgs = tuple[str, str, str, tuple[str, ...], str, tuple[str, ...], bool]


def encode_request(request: Request) -> RequestFields:
    return {
        "session": request.session,
        "request": request.request,
        "action": request.action,
        "resources": list(request.resources),
        "call": request.call,
        "patterns": list(request.patterns),
        "always": request.always,
    }


def decode_request(form: RequestFields) -> RequestArgs:
    """In the order both records take them."""
    return (
        form["session"],
        form["request"],
        form["action"],
        tuple(form["resources"]),
        form["call"],
        tuple(form["patterns"]),
        form["always"],
    )
