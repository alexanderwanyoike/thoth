"""opencode's event stream, read into the Engine's events in Osiris's action names."""

from __future__ import annotations

import base64
import binascii
import re
from collections.abc import Callable
from pathlib import PurePath
from typing import Any

from thoth.engine import (
    Action,
    Answered,
    Choice,
    Delivered,
    Event,
    Failed,
    Finished,
    FormAsked,
    FormField,
    ModelRef,
    Stopped,
    Text,
    Tokens,
    ToolCalled,
    ToolFinished,
    ToolPicture,
    ToolRequested,
)
from thoth.engine.adapters.opencode.fields import fields_of
from thoth.engine.adapters.opencode.model_reference import model_ref

#: How a subagent's reply comes back: its child session's answer in a tag.
_SUBAGENT = re.compile(r"\A<subagent [^>]*>\n?(.*?)\n?</subagent>\Z", re.DOTALL)


def _unwrapped(output: str) -> str:
    found = _SUBAGENT.match(output)
    return found.group(1) if found else output


def _finished(session: str, data: dict[str, Any]) -> ToolFinished:
    """The text a tool gave back, and the pictures; another file it gave is
    left out."""
    output = _unwrapped(
        "".join(
            part.get("text", "")
            for part in data.get("content") or []
            if part.get("type") == "text"
        )
    )
    exit_status = (data.get("metadata") or {}).get("exit")
    return ToolFinished(
        session,
        data["id"],
        output,
        error=(data.get("error") or {}).get("message", ""),
        exit=exit_status if isinstance(exit_status, int) else None,
        pictures=tuple(
            picture
            for part in data.get("content") or []
            if (picture := _picture(part)) is not None
        ),
    )


def _picture(part: dict[str, Any]) -> ToolPicture | None:
    """A picture given inline as a data URI, as opencode gives every file a
    tool returns unless its experimental blob store is on."""
    mime, uri = part.get("mime", ""), part.get("uri", "")
    head, _, body = uri.partition(",")
    if part.get("type") != "file" or not mime.startswith("image/"):
        return None
    if head != f"data:{mime};base64":
        return None
    try:
        data = base64.b64decode(body, validate=True)
    except binascii.Error:
        return None
    return ToolPicture(mime, PurePath(part.get("name") or "picture").name, data)


def _tool(
    kind: str, session: str, data: dict[str, Any], name: str = ""
) -> ToolCalled | ToolRequested | ToolFinished:
    """A tool call, the permission it asks for, or how it ended."""
    if kind == "session.tool.called":
        given = data.get("input", {})
        return ToolCalled(
            session, data["id"], given, data["executed"], name, fields_of(given)
        )
    if kind == "permission.asked":
        return tool_requested(session, data)
    return _finished(session, data)


#: opencode's tools and permissions, as Osiris names their actions: 1.x
#: named the command tool bash, and several of its tools edit.
_OSIRIS_NAMES: dict[str, Action] = {
    "read": Action.READ,
    "edit": Action.EDIT,
    "write": Action.EDIT,
    "patch": Action.EDIT,
    "apply_patch": Action.EDIT,
    "list": Action.LIST,
    "glob": Action.FIND,
    "grep": Action.SEARCH,
    "webfetch": Action.FETCH,
    "websearch": Action.SEARCH_WEB,
    "web_search": Action.SEARCH_WEB,
    "shell": Action.COMMAND,
    "bash": Action.COMMAND,
    "external_directory": Action.OUTSIDE_FOLDER,
    "subagent": Action.SUBAGENT,
    "todowrite": Action.TASKS,
    "question": Action.QUESTION,
    "skill": Action.SKILL,
}


def osiris_name(name: str) -> str:
    """Osiris's name for an opencode tool or permission; any other, an
    Osiris tool or another server's, keeps its own."""
    return _OSIRIS_NAMES.get(name, name)


def tool_requested(session: str, data: dict[str, Any]) -> ToolRequested:
    return ToolRequested(
        session,
        data["id"],
        osiris_name(data["action"]),
        tuple(data["resources"]),
        (data.get("source") or {}).get("id", ""),
        tuple(data.get("save") or ()),
    )


def form_asked(form: dict[str, Any]) -> FormAsked:
    """A form opencode opens for the person, such as its question tool's."""
    return FormAsked(
        form["sessionID"],
        form["id"],
        tuple(
            FormField(
                field["key"],
                field.get("title", ""),
                field.get("description", ""),
                tuple(
                    Choice(
                        option["value"], option["label"], option.get("description", "")
                    )
                    for option in field.get("options") or ()
                ),
                multiple=field["type"] == "multiselect",
                custom=field.get("custom", False),
            )
            for field in form["fields"]
        ),
    )


_BY_KIND: dict[object, Callable[[str, dict[str, Any]], Event]] = {
    "session.text.delta": lambda session, data: Text(session, data["delta"]),
    "session.inbox.delivered": lambda session, data: Delivered(
        session, data["inboxID"]
    ),
    "session.execution.succeeded": lambda session, _data: Finished(session),
    "session.execution.interrupted": lambda session, _data: Stopped(session),
    "session.execution.failed": lambda session, data: Failed(
        session, data.get("error", {}).get("message", "")
    ),
    "form.created": lambda _session, data: form_asked(data["form"]),
}


class EventReader:
    """Turns opencode's events into the Engine's.

    A finished step reports its tokens but not its model; the model was named
    when the step started, so it is remembered until then.
    """

    def __init__(self) -> None:
        self._models: dict[str, ModelRef] = {}
        #: Each call's tool, named before the call is reported.
        self._names: dict[str, str] = {}

    def read(self, event: dict[str, Any]) -> Event | None:
        kind, data = event.get("type"), event.get("data", {})
        session = data.get("sessionID", "")
        if (made := _BY_KIND.get(kind)) is not None:
            return made(session, data)
        match kind:
            case "session.step.started":
                self._models[data["assistantMessageID"]] = model_ref(data["model"])
            case (
                "session.tool.called"
                | "permission.asked"
                | "session.tool.success"
                | "session.tool.failed"
            ):
                return _tool(kind, session, data, self._names.pop(data.get("id"), ""))
            case "session.tool.input.started":
                self._names[data["id"]] = osiris_name(data.get("name", ""))
            case "session.step.ended":
                return self._answered(session, data)
        return None

    def _answered(self, session: str, data: dict[str, Any]) -> Answered | None:
        model = self._models.pop(data["assistantMessageID"], None)
        if model is None:
            return None
        tokens = data["tokens"]
        return Answered(
            session,
            model,
            Tokens(
                input=tokens["input"],
                output=tokens["output"],
                reasoning=tokens["reasoning"],
                cache_read=tokens["cache"]["read"],
                cache_write=tokens["cache"]["write"],
            ),
            cost=float(data.get("cost", 0)),
        )
