"""The opencode Engine's calls: the Engine port, and the other ports the
window uses. What opencode reports is recorded in the note on ADR 0015."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import Any

from osiris.platform import HttpClient, HttpError

from thoth.connectors import State
from thoth.context import CHARACTERS, KINDS, ContextUse
from thoth.engine import (
    Attachment,
    Event,
    FormAnswer,
    FormAsked,
    ModelRef,
    Past,
    PastTurn,
    Question,
    Reply,
    Revert,
    ToolRequested,
)
from thoth.engine.adapters.opencode.events import (
    EventReader,
    form_asked,
    osiris_name,
    tool_requested,
)
from thoth.engine.adapters.opencode.messages import (
    attachments,
    context_parts,
    file_changes,
    message_text,
    past_turns,
    tokens_in_use,
)
from thoth.engine.adapters.opencode.model_reference import model_ref, reference
from thoth.engine.adapters.opencode.recovery_boundary import RecoveryBoundary
from thoth.engine.adapters.opencode.service import Service, in_folder
from thoth.picker import Entry
from thoth.saved_rules import SavedRule
from thoth.skill_rules import SkillInfo
from thoth.titles import title_of

#: Marks a session as the Harness's, so its history leaves out the sessions
#: opencode's own terminal application opens on the same service.
MINE = {"osiris": "harness"}
#: How many sessions and messages a history reads; more is older than anyone
#: scrolls to.
HISTORY_LIMIT = 200
#: What the Harness called every session before it marked and named them.
UNMARKED_TITLE = "Osiris Harness"
#: opencode serves at most this many messages a page.
MESSAGE_LIMIT = 200


#: The largest file opencode 2.2.4 reads into a message.
_LARGEST_FILE = 20 * 1024 * 1024


class OpencodeEngine:
    def __init__(self, http: HttpClient, service: Service) -> None:
        self._http = http
        self._service = service
        self._recovery: RecoveryBoundary | None = None

    def _request(self, method: str, path: str, body: object | None = None) -> Any:
        return self._http.request(
            method, self._service.url + path, body=body, headers=self._service.headers()
        )

    def _get(self, path: str) -> Any:
        return self._request("GET", path)

    def _post(self, path: str, body: object | None = None) -> Any:
        return self._request("POST", path, body)

    def start(
        self, model: ModelRef | None = None, directory: Path | None = None
    ) -> str:
        body: dict[str, object] = {
            "title": "Osiris Harness",
            "metadata": MINE,
        }
        if directory is not None:
            body["location"] = {"directory": str(directory)}
        if model is not None:
            body["model"] = reference(model)
        session: str = self._post("/api/session", body)["data"]["id"]
        return session

    def refusal(
        self,
        attachments: tuple[Attachment, ...],
        session: str | None,
        model: ModelRef | None,
        folder: Path,
    ) -> str | None:
        for attachment in attachments:
            if attachment.kind == "video":
                return "Videos cannot be sent yet."
            if attachment.size > _LARGEST_FILE:
                return (
                    f"This picture is larger than {_LARGEST_FILE // 2**20} MiB, "
                    "the most opencode can send."
                )
        listed = self._model_info(session, model, folder)
        if listed is None or "image" in listed["capabilities"]["input"]:
            return None
        return (
            f"{listed['name']} cannot see pictures. Choose a model that can, "
            "or send the question without the picture."
        )

    def as_stills(self, attachment: Attachment) -> bool:
        """opencode gives the model no video, only a short note in its place."""
        return attachment.kind == "video"

    def _model_info(
        self, session: str | None, model: ModelRef | None, folder: Path
    ) -> dict[str, Any] | None:
        """How opencode describes the model a question goes to: the
        Conversation's own, or ``model`` for a new one, or opencode's default
        for the folder when there is neither. None when it cannot say: the
        provider then answers for its model, where a guess here would refuse
        pictures a model can see."""
        try:
            if session is not None:
                chosen = self._get(f"/api/session/{session}")["data"].get("model")
                model = chosen and ModelRef(chosen["providerID"], chosen["id"])
            found: dict[str, Any] = (
                self._get(f"/api/model/default{in_folder(folder)}")["data"]
                if model is None
                else next(
                    entry
                    for entry in self._get(f"/api/model{in_folder(folder)}")["data"]
                    if (entry["providerID"], entry["id"])
                    == (model.provider, model.model)
                )
            )
            if isinstance(found["capabilities"]["input"], list) and isinstance(
                found["name"], str
            ):
                return found
        except HttpError, KeyError, TypeError, AttributeError, StopIteration:
            pass
        return None

    def send(self, session: str, question: Question) -> str:
        """opencode puts the message in the session's inbox, delivered at the
        model's next step if it is busy, and answers with the item."""
        body: dict[str, Any] = {
            "text": message_text(question),
            **attachments(question),
        }
        item = self._post(f"/api/session/{session}/prompt", body)
        return str((item or {}).get("data", {}).get("id", ""))

    def withdraw(self, session: str, message: str) -> None:
        self._request("DELETE", f"/api/session/{session}/inbox/{message}")

    def reply(self, session: str, request: str, answer: Reply, message: str) -> None:
        try:
            self._post(
                f"/api/session/{session}/permission/{request}/reply",
                {"decision": answer.value, "message": message},
            )
        except HttpError as error:
            # Rejecting one of a step's requests withdraws the others, so a reply
            # can arrive after its request is gone.
            if error.status != 404:
                raise

    def answer_form(
        self, session: str, form: str, answers: Mapping[str, FormAnswer]
    ) -> None:
        try:
            self._post(
                f"/api/session/{session}/form/{form}/reply",
                {
                    "answer": {
                        key: value if isinstance(value, str) else list(value)
                        for key, value in answers.items()
                    }
                },
            )
        except HttpError as error:
            # A stop cancels the form, settling it, before the reply lands.
            if error.status not in (404, 409):
                raise

    def revert(self, session: str, message: str) -> Revert:
        staged = self._post(
            f"/api/session/{session}/revert/stage",
            {"messageID": message, "files": True},
        )["data"]
        return Revert(
            file_changes(staged.get("files", [])), restorable="snapshot" in staged
        )

    def keep_revert(self, session: str) -> None:
        self._post(f"/api/session/{session}/revert/commit")

    def cancel_revert(self, session: str) -> None:
        self._request("DELETE", f"/api/session/{session}/revert")

    def stop(self, session: str) -> None:
        self._post(f"/api/session/{session}/interrupt")

    def cut_in(self, session: str) -> None:
        self._post(f"/api/session/{session}/interrupt?resume=true")

    def switch_model(self, session: str, model: ModelRef) -> None:
        self._post(f"/api/session/{session}/model", {"model": reference(model)})

    def attach_tools(self, name: str, command: list[str], directory: Path) -> None:
        path = f"/api/experimental/mcp/{name}{in_folder(directory)}"
        # opencode keeps a running server whose registration is unchanged, which
        # would keep serving the code from before an update.
        try:
            self._request("DELETE", path)
        except HttpError as error:
            if error.status != 404:
                raise
        self._request("PUT", path, {"config": {"type": "local", "command": command}})

    def context_use(self, session: str) -> ContextUse:
        reply: Any = self._get(f"/api/session/{session}/context")
        characters = dict.fromkeys(KINDS, 0)
        used = 0
        for message in reply["data"]:
            for kind, text in context_parts(message):
                characters[kind] += len(text)
            if message["type"] == "assistant" and "tokens" in message:
                used = tokens_in_use(message["tokens"])
        return ContextUse(
            {kind: count // CHARACTERS for kind, count in characters.items()}, used
        )

    def connector_states(self, directory: Path) -> dict[str, State]:
        reply: Any = self._get(f"/api/mcp{in_folder(directory)}")
        return {
            server["name"]: State(
                server["status"]["status"],
                server["status"].get("error", ""),
                server.get("integrationID", ""),
            )
            for server in reply["data"]
        }

    def has_tools(self, name: str, directory: Path) -> bool:
        state = self.connector_states(directory).get(name)
        return state is not None and state.running

    def resources(self, directory: Path) -> list[Entry]:
        reply: Any = self._get(f"/api/mcp/resource{in_folder(directory)}")
        return [
            Entry(
                "resource",
                found["uri"],
                found["name"],
                ": ".join(filter(None, (found["server"], found.get("description")))),
            )
            for found in reply["data"]["resources"]
        ]

    def skill_details(self, directory: Path) -> list[SkillInfo]:
        reply: Any = self._get(f"/api/skill{in_folder(directory)}")
        return [
            SkillInfo(
                found["id"],
                found["name"],
                found.get("description", ""),
                found["path"],
                found["content"],
            )
            for found in reply["data"]
        ]

    def saved_rules(self) -> list[SavedRule]:
        reply: Any = self._get("/api/permission/saved")
        projects: Any = self._get("/api/project")
        where = {project["id"]: Path(project["canonical"]) for project in projects}
        return [
            SavedRule(
                rule["id"],
                osiris_name(rule["action"]),
                rule["resource"],
                where.get(rule["projectID"]),
            )
            for rule in reply["data"]
        ]

    def remove_saved_rule(self, rule: str) -> None:
        self._request("DELETE", f"/api/permission/saved/{rule}")

    def waiting(self, session: str) -> list[ToolRequested | FormAsked]:
        """What the session still waits on the person for, as it was asked."""
        requests = self._permissions(session, session)
        active = self._recovery.active if self._recovery else self._active()
        for child in active.get(session, []):
            requests.extend(self._permissions(session, child))
        forms: Any = self._get(f"/api/session/{session}/form")
        return [*requests, *(form_asked(form) for form in forms["data"])]

    def _permissions(self, session: str, owner: str) -> list[ToolRequested]:
        try:
            requests = self._get(f"/api/session/{owner}/permission")["data"]
        except HttpError as error:
            if error.status != 404 or owner == session:
                raise
            return []
        return [
            tool_requested(owner, request).for_conversation(session)
            for request in requests
        ]

    def skills(self, directory: Path) -> list[Entry]:
        reply: Any = self._get(f"/api/skill{in_folder(directory)}")
        return [
            Entry("skill", skill["id"], skill["id"], skill.get("description", ""))
            for skill in reply["data"]
        ]

    def rename(self, session: str, title: str) -> None:
        self._request("PATCH", f"/api/session/{session}", {"title": title})

    def archive(self, session: str) -> None:
        self._request(
            "PATCH", f"/api/session/{session}", {"metadata": {**MINE, "archived": True}}
        )

    def delete(self, session: str) -> None:
        self._request("DELETE", f"/api/session/{session}")

    def where(self, session: str) -> Path:
        return Path(
            self._get(f"/api/session/{session}")["data"]["location"]["directory"]
        )

    def move(self, session: str, directory: Path) -> None:
        self._post(f"/api/session/{session}/move", {"directory": str(directory)})

    def active_sessions(self) -> frozenset[str]:
        active = self._active()
        if self._recovery is not None:
            self._recovery.active = active
        return frozenset(active)

    def _active(self) -> dict[str, list[str]]:
        active: dict[str, list[str]] = {}
        for session in self._get("/api/session/active")["data"]:
            root = self._root(session)
            if root is None:
                continue
            conversation, record = root
            if conversation not in active and not self._owned(conversation, record):
                continue
            children = active.setdefault(conversation, [])
            if session != conversation:
                children.append(session)
        return active

    def _root(self, session: str) -> tuple[str, dict[str, Any]] | None:
        seen: set[str] = set()
        try:
            while session not in seen:
                seen.add(session)
                record = self._get(f"/api/session/{session}")["data"]
                if not record.get("parentID"):
                    return session, record
                session = record["parentID"]
        except HttpError as error:
            if error.status != 404:
                raise
        return None

    def _owned(self, session: str, record: dict[str, Any]) -> bool:
        return (record.get("metadata") or {}).get("osiris") == MINE["osiris"] or (
            record.get("title") == UNMARKED_TITLE and self._adopt(session) is not None
        )

    def conversations(self) -> list[Past]:
        sessions = self._get(f"/api/session?limit={HISTORY_LIMIT}")["data"]
        found = []
        for session in sessions:
            metadata = session.get("metadata") or {}
            if metadata.get("archived") or session.get("parentID"):
                continue
            if metadata.get("osiris") != MINE["osiris"]:
                if session.get("title") != UNMARKED_TITLE:
                    continue
                adopted = self._adopt(session["id"])
                if adopted is None:
                    continue
                session = {**session, "title": adopted}
            model = session.get("model")
            found.append(
                Past(
                    session["id"],
                    session.get("title", ""),
                    Path(session["location"]["directory"]),
                    # Renaming and moving touch "updated"; "idle" is the last work.
                    session["time"].get("idle", session["time"]["updated"]) / 1000,
                    model=model_ref(model) if model else None,
                )
            )
        return sorted(found, key=lambda past: past.updated, reverse=True)

    def _adopt(self, session: str) -> str | None:
        """Name and mark one of the Harness's sessions from before it marked
        its own; None for one in which nothing was asked."""
        turns = self.history(session)
        if not turns:
            return None
        title = title_of(turns[0].question)
        self._request(
            "PATCH", f"/api/session/{session}", {"title": title, "metadata": MINE}
        )
        return title

    def _messages(self, session: str) -> list[dict[str, Any]]:
        """Every message of a session, oldest first, a page at a time; a cursor
        carries its order, so only the first page names it."""
        base = f"/api/session/{session}/message?limit={MESSAGE_LIMIT}"
        page = self._get(f"{base}&order=asc")
        messages = list(page["data"])
        while len(page["data"]) == MESSAGE_LIMIT and (page.get("cursor") or {}).get(
            "next"
        ):
            page = self._get(f"{base}&cursor={page['cursor']['next']}")
            messages.extend(page["data"])
        return messages

    def history(self, session: str) -> list[PastTurn]:
        messages = self._messages(session)
        if self._recovery is not None:
            self._recovery.remember(session, messages)
        return past_turns(messages)

    def action(self, server: str, tool: str) -> str:
        return f"{server}_{tool}"

    def events(self, on_ready: Callable[[], None] | None = None) -> Iterator[Event]:
        reader = EventReader()
        boundary = RecoveryBoundary()
        lines = self._http.lines(
            self._service.url + "/api/event", headers=self._service.headers()
        )
        for line in lines:
            if not line.startswith("data:"):
                continue
            if on_ready is not None:
                self._recovery = boundary
                try:
                    on_ready()
                finally:
                    self._recovery = None
                on_ready = None
            packet = json.loads(line.removeprefix("data:"))
            if boundary.includes(packet):
                continue
            event = reader.read(packet)
            if isinstance(event, ToolRequested):
                root = self._root(event.session)
                if root is None:
                    continue
                event = event.for_conversation(root[0])
            if event is not None:
                yield event
