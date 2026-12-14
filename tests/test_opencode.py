"""The opencode adapter, against events recorded from opencode 2.0.32."""

from __future__ import annotations

import base64
import json
from dataclasses import replace
from pathlib import Path

import pytest
from osiris.platform import (
    FakeFileSystem,
    FakeHttpClient,
    FakeIdentity,
    FakeRunner,
    HttpError,
)

from thoth.engine import (
    Action,
    ActionFields,
    Answered,
    Attachment,
    Choice,
    Delivered,
    EngineBusy,
    EngineError,
    EngineNotFound,
    Failed,
    FileChange,
    Finished,
    FormAsked,
    FormField,
    ModelRef,
    Past,
    PastTurn,
    Question,
    Reply,
    Revert,
    Stopped,
    Text,
    Tokens,
    ToolCalled,
    ToolFinished,
    ToolPicture,
    ToolRequested,
)
from thoth.engine.adapters.opencode import (
    OpencodeEngine,
    Service,
    ServiceClient,
    locate,
)
from thoth.engine.adapters.opencode.service import SERVICE_FILE, in_folder
from thoth.picker import Entry, Reference

URL = "http://127.0.0.1:49374"
SESSION = "ses_eb47d80feffe3d0JrczUcoVEMq"
GPT5 = ModelRef("openai", "gpt-5")
PICTURE = Attachment("a1", "image/png", "shot.png", Path("/home/tester/kept/a1"), 2048)
STEP = "msg_14b827f39001PUnYctEeCQ7CBJ"
PICKLE = {"id": "big-pickle", "providerID": "opencode"}


def posted(http: FakeHttpClient, index: int = 0) -> dict[str, object]:
    """The body of the ``index``-th POST the adapter made."""
    bodies = [body for method, _, body in http.requests if method == "POST"]
    body = bodies[index]
    assert isinstance(body, dict)
    return body


# A plain answer, as the event stream delivered it (fields trimmed).
ANSWER = [
    {"type": "server.connected", "data": {}},
    {"type": "session.execution.started", "data": {"sessionID": SESSION}},
    {
        "type": "session.step.started",
        "data": {
            "sessionID": SESSION,
            "agent": "build",
            "model": PICKLE,
            "assistantMessageID": STEP,
        },
    },
    {
        "type": "session.text.delta",
        "data": {"sessionID": SESSION, "assistantMessageID": STEP, "delta": "hello "},
    },
    {
        "type": "session.text.delta",
        "data": {"sessionID": SESSION, "assistantMessageID": STEP, "delta": "there"},
    },
    {
        "type": "session.step.ended",
        "data": {
            "sessionID": SESSION,
            "assistantMessageID": STEP,
            "finish": "stop",
            "cost": 0,
            "tokens": {
                "input": 148,
                "output": 11,
                "reasoning": 79,
                "cache": {"read": 4004, "write": 0},
            },
        },
    },
    {"type": "session.usage.updated", "data": {"sessionID": SESSION, "cost": 0}},
    {"type": "session.execution.succeeded", "data": {"sessionID": SESSION}},
]

# The model reaching for the shell in a session that asks for everything.
TOOL = [
    {
        "type": "session.tool.called",
        "data": {
            "sessionID": SESSION,
            "assistantMessageID": STEP,
            "id": "bc9122d7",
            "input": {"command": "ls /etc"},
            "executed": False,
        },
    },
    {
        "type": "session.tool.input.started",
        "data": {"sessionID": SESSION, "id": "bc9122d7", "name": "shell"},
    },
    {
        "type": "permission.asked",
        "data": {
            "id": "per_14b99bc5a001drhmJZhNc5wHRG",
            "sessionID": SESSION,
            "action": "shell",
            "resources": ["ls /etc"],
            "save": ["ls *"],
        },
    },
]

FREE_TIER_REFUSAL = {
    "type": "session.execution.failed",
    "data": {
        "sessionID": SESSION,
        "error": {
            "type": "provider.auth",
            "message": "OpenCode's free tier can only be used from within OpenCode.",
            "status": 403,
        },
    },
}


def stream(*events: dict[str, object]) -> list[str]:
    """Events framed as the server sends them, heartbeats included."""
    lines: list[str] = []
    for event in events:
        lines += [f"data: {json.dumps(event)}", "", ": heartbeat", ""]
    return lines


def engine(http: FakeHttpClient) -> OpencodeEngine:
    return OpencodeEngine(ServiceClient(http, Service(URL, "secret")))


class TestLocate:
    def test_the_service_is_started_then_read_from_its_state_file(self) -> None:
        home = Path("/home/tester")
        files = FakeFileSystem()
        files.write(
            home / SERVICE_FILE,
            json.dumps({"url": URL, "password": "secret", "pid": 4242}),
        )
        runner = FakeRunner()

        service = locate(files, FakeIdentity(home=home), runner)

        assert service == Service(URL, "secret", pid=4242)
        assert runner.commands == ["opencode service start"]

    def test_the_password_is_sent_as_basic_auth_for_the_opencode_user(self) -> None:
        token = base64.b64encode(b"opencode:secret").decode()
        assert Service(URL, "secret").headers() == {"Authorization": f"Basic {token}"}


class TestSessions:
    def test_a_session_brings_no_rules_so_the_engines_own_decide(self) -> None:
        """Rules sent with a session would override the person's (ADR 0020)."""
        http = FakeHttpClient(
            replies={("POST", f"{URL}/api/session"): {"data": {"id": SESSION}}}
        )
        assert engine(http).start() == SESSION
        _, _, body = http.requests[0]
        assert isinstance(body, dict)
        assert "permissions" not in body

    def test_a_chosen_model_is_named_on_the_session(self) -> None:
        http = FakeHttpClient(
            replies={("POST", f"{URL}/api/session"): {"data": {"id": SESSION}}}
        )
        engine(http).start(ModelRef("openai", "gpt-5.5"))
        _, _, body = http.requests[0]
        assert isinstance(body, dict)
        assert body["model"] == {"providerID": "openai", "id": "gpt-5.5"}

    def test_a_chosen_effort_level_is_named_on_a_new_session(self) -> None:
        http = FakeHttpClient(
            replies={
                ("POST", f"{URL}/api/session"): {"data": {"id": SESSION}},
            }
        )
        engine(http).start(ModelRef("openai", "gpt-6.2-sol", "low"))
        assert posted(http)["model"] == {
            "providerID": "openai",
            "id": "gpt-6.2-sol",
            "variant": "low",
        }

    def test_a_level_is_sent_without_reading_the_model_list(self) -> None:
        """Review of PR 197: the accounts module drops a level the model does
        not list once per connection, so a new session or a switch needs
        only its own call, and does not fail when the list cannot be read."""
        http = FakeHttpClient(
            replies={
                ("POST", f"{URL}/api/session"): {"data": {"id": SESSION}},
                ("POST", f"{URL}/api/session/{SESSION}/model"): {"data": {}},
            }
        )
        model = ModelRef("openai", "gpt-6.2-sol", "high")
        engine(http).start(model)
        engine(http).switch_model(SESSION, model)
        assert [method for method, _, _ in http.requests] == ["POST", "POST"]

    def test_a_session_can_start_in_a_folder(self) -> None:
        http = FakeHttpClient(
            replies={("POST", f"{URL}/api/session"): {"data": {"id": SESSION}}}
        )
        engine(http).start(directory=Path("/home/tester"))
        _, _, body = http.requests[0]
        assert isinstance(body, dict)
        assert body["location"] == {"directory": "/home/tester"}

    def test_sending_posts_the_text_as_a_prompt(self) -> None:
        path = f"{URL}/api/session/{SESSION}/prompt"
        http = FakeHttpClient(replies={("POST", path): {"data": {}}})
        engine(http).send(SESSION, Question("hello"))
        assert http.requests == [("POST", path, {"text": "hello"})]

    def test_files_and_skills_picked_go_with_the_text_as_attachments(self) -> None:
        """As opencode 2.2.4 takes them: each with where it is mentioned."""
        from thoth.picker import Entry, Reference

        path = f"{URL}/api/session/{SESSION}/prompt"
        http = FakeHttpClient(replies={("POST", path): {"data": {}}})
        readme = Entry("file", "/home/tester/Code/timer/README.md", "README.md", "")
        review = Entry("skill", "review", "review", "Review a change")
        text = "/review @README.md please"
        engine(http).send(
            SESSION,
            Question(text, (Reference(review, 0, 7), Reference(readme, 8, 18))),
        )
        assert http.requests == [
            (
                "POST",
                path,
                {
                    "text": text,
                    "files": [
                        {
                            "uri": "file:///home/tester/Code/timer/README.md",
                            "name": "README.md",
                            "mention": {"start": 8, "end": 18, "text": "@README.md"},
                        }
                    ],
                    "skills": [
                        {
                            "id": "review",
                            "mention": {"start": 0, "end": 7, "text": "/review"},
                        }
                    ],
                },
            )
        ]

    def test_an_attached_picture_goes_as_a_file_of_the_message(self) -> None:
        """As opencode 2.2.4 takes a file: by its URI and name; a picture has
        no mention, as the text does not name it."""
        path = f"{URL}/api/session/{SESSION}/prompt"
        http = FakeHttpClient(replies={("POST", path): {"data": {}}})
        engine(http).send(SESSION, Question("what is this?", attachments=(PICTURE,)))
        assert http.requests == [
            (
                "POST",
                path,
                {
                    "text": "what is this?",
                    "files": [
                        {"uri": "file:///home/tester/kept/a1", "name": "shot.png"}
                    ],
                },
            )
        ]

    def test_a_note_goes_after_the_persons_words(self) -> None:
        """Card 7: the line that says a video went as stills is Thoth's, not
        the person's, so it follows their words."""
        path = f"{URL}/api/session/{SESSION}/prompt"
        http = FakeHttpClient(replies={("POST", path): {"data": {}}})
        question = Question("what happens here?", notes=("bug.mp4 went as stills.",))

        engine(http).send(SESSION, question)

        assert http.requests[0][2]["text"] == (
            "what happens here?\n\n[Osiris: bug.mp4 went as stills.]"
        )

    def test_a_past_question_shows_the_persons_words_without_notes(self) -> None:
        http = FakeHttpClient(
            replies={
                (
                    "GET",
                    f"{URL}/api/session/{SESSION}/message?limit=200&order=asc",
                ): {
                    "data": [
                        {
                            "id": "m1",
                            "type": "user",
                            "text": (
                                "what happens here?"
                                "\n\n[Osiris: bug.mp4 went as stills.]"
                            ),
                        },
                    ]
                }
            }
        )

        assert engine(http).history(SESSION)[0].question == "what happens here?"

    #: The Conversation's folder; its Project's config can add models.
    FOLDER = Path("/home/tester")
    MODELS = f"{URL}/api/model{in_folder(FOLDER)}"

    def models_reply(self, *inputs: str) -> dict[tuple[str, str], object]:
        """As opencode 2.2.4 lists a model: what it takes in, by kind."""
        model = {
            "providerID": "openai",
            "id": "gpt-5",
            "name": "GPT-5",
            "capabilities": {"tools": True, "input": list(inputs), "output": ["text"]},
        }
        return {("GET", self.MODELS): {"data": [model]}}

    def test_a_picture_goes_to_a_model_that_can_see_pictures(self) -> None:
        http = FakeHttpClient(replies=self.models_reply("text", "image"))
        assert engine(http).refusal((PICTURE,), None, GPT5, self.FOLDER) is None

    def test_a_picture_is_refused_for_a_model_that_cannot_see_pictures(self) -> None:
        http = FakeHttpClient(replies=self.models_reply("text"))
        assert engine(http).refusal((PICTURE,), None, GPT5, self.FOLDER) == (
            "GPT-5 cannot see pictures. Choose a model that can, "
            "or send the question without the picture."
        )

    def test_a_picture_larger_than_opencode_takes_is_refused(self) -> None:
        """opencode 2.2.4 reads a file of up to 20 MiB into a message."""
        http = FakeHttpClient(replies=self.models_reply("text", "image"))
        large = replace(PICTURE, size=20 * 1024 * 1024 + 1)
        assert engine(http).refusal((large,), None, GPT5, self.FOLDER) == (
            "This picture is larger than 20 MiB, the most opencode can send."
        )

    DEFAULT = f"{URL}/api/model/default{in_folder(FOLDER)}"

    def test_with_the_engines_own_model_its_default_is_asked_about(self) -> None:
        """With no model chosen, opencode uses its default for the folder,
        which it names with what it takes."""
        default = {
            "providerID": "openai",
            "id": "gpt-5",
            "name": "GPT-5",
            "capabilities": {"tools": True, "input": ["text"], "output": ["text"]},
        }
        http = FakeHttpClient(replies={("GET", self.DEFAULT): {"data": default}})
        assert engine(http).refusal((PICTURE,), None, None, self.FOLDER) == (
            "GPT-5 cannot see pictures. Choose a model that can, "
            "or send the question without the picture."
        )

    @pytest.mark.parametrize(
        "default", (HttpError(500, "busy"), {"data": None}), ids=("unreachable", "none")
    )
    def test_a_picture_goes_when_opencode_has_no_default_to_name(
        self, default: object
    ) -> None:
        http = FakeHttpClient(replies={("GET", self.DEFAULT): default})
        assert engine(http).refusal((PICTURE,), None, None, self.FOLDER) is None

    def test_opencode_takes_a_video_only_as_stills(self) -> None:
        """opencode gives the model no video, only a note in its place."""
        video = replace(PICTURE, mime="video/mp4", name="bug.mp4")
        http = FakeHttpClient()

        assert engine(http).as_stills(video)
        assert not engine(http).as_stills(PICTURE)

    def test_a_video_is_refused_until_thoth_sends_its_stills(self) -> None:
        http = FakeHttpClient(replies=self.models_reply("text", "image"))
        video = replace(PICTURE, mime="video/mp4", name="bug.mp4")
        assert (
            engine(http).refusal((video,), None, GPT5, self.FOLDER)
            == "Videos cannot be sent yet."
        )

    def test_a_conversation_is_asked_about_by_its_own_model(self) -> None:
        """The default only says what a new Conversation opens on."""
        session = {"data": {"model": {"providerID": "openai", "id": "gpt-5"}}}
        http = FakeHttpClient(
            replies={
                ("GET", f"{URL}/api/session/{SESSION}"): session,
                **self.models_reply("text"),
            }
        )
        default = ModelRef("deepseek", "deepseek-reasoner")
        assert engine(http).refusal((PICTURE,), SESSION, default, self.FOLDER) == (
            "GPT-5 cannot see pictures. Choose a model that can, "
            "or send the question without the picture."
        )

    def test_a_conversation_on_the_engines_own_model_takes_a_picture(self) -> None:
        http = FakeHttpClient(
            replies={("GET", f"{URL}/api/session/{SESSION}"): {"data": {"id": SESSION}}}
        )
        assert engine(http).refusal((PICTURE,), SESSION, GPT5, self.FOLDER) is None

    @pytest.mark.parametrize(
        "listed",
        (
            HttpError(500, "busy"),
            {"data": [{"providerID": "openai", "id": "gpt-5"}]},
            {"data": [{"providerID": "openai", "id": "o3", "name": "o3"}]},
        ),
        ids=("unreachable", "an unknown shape", "not listed"),
    )
    def test_a_picture_goes_when_opencode_cannot_say_what_the_model_takes(
        self, listed: object
    ) -> None:
        """The provider then answers for its model; a guess here would refuse
        pictures a model can see."""
        http = FakeHttpClient(replies={("GET", self.MODELS): listed})
        assert engine(http).refusal((PICTURE,), None, GPT5, self.FOLDER) is None

    @pytest.mark.parametrize(
        "session",
        (
            HttpError(500, "busy"),
            {"data": None},
            {"data": {"model": {"providerID": "openai"}}},
        ),
        ids=("unreachable", "no data", "a model with no id"),
    )
    def test_a_picture_goes_when_opencode_cannot_say_a_conversations_model(
        self, session: object
    ) -> None:
        """As with the model list: the provider answers, and the turn never
        waits on an error the person cannot fix."""
        http = FakeHttpClient(
            replies={
                ("GET", f"{URL}/api/session/{SESSION}"): session,
                **self.models_reply("text"),
            }
        )
        assert engine(http).refusal((PICTURE,), SESSION, GPT5, self.FOLDER) is None

    @pytest.mark.parametrize(
        ("name", "uri"),
        (
            ("a#b.md", "file:///home/tester/Code/timer/a%23b.md"),
            ("why?.md", "file:///home/tester/Code/timer/why%3F.md"),
            ("100%.md", "file:///home/tester/Code/timer/100%25.md"),
        ),
    )
    def test_a_picked_file_is_named_to_opencode_exactly(
        self, name: str, uri: str
    ) -> None:
        """opencode parses the URI; a # or ? in a name would cut it short and
        a % would read as an escape, naming another file."""
        path = f"{URL}/api/session/{SESSION}/prompt"
        http = FakeHttpClient(replies={("POST", path): {"data": {}}})
        picked = Entry("file", f"/home/tester/Code/timer/{name}", name, "")
        engine(http).send(SESSION, Question("@x", (Reference(picked, 0, 2),)))
        (_, _, body), *_ = http.requests
        assert body["files"][0]["uri"] == uri

    def test_sending_gives_back_where_the_message_waits_until_delivered(self) -> None:
        """As opencode 2.2.4 answers a prompt: with the inbox item it made."""
        path = f"{URL}/api/session/{SESSION}/prompt"
        http = FakeHttpClient(
            replies={("POST", path): {"data": {"id": "msg_1", "delivery": "steer"}}}
        )
        assert engine(http).send(SESSION, Question("stop at ten")) == "msg_1"

    def test_a_waiting_message_can_be_withdrawn(self) -> None:
        path = f"{URL}/api/session/{SESSION}/inbox/msg_1"
        http = FakeHttpClient(replies={("DELETE", path): None})
        engine(http).withdraw(SESSION, "msg_1")
        assert http.requests == [("DELETE", path, None)]

    def test_cutting_in_interrupts_and_resumes_with_what_is_waiting(self) -> None:
        """As opencode 2.2.4 documents it: resume=true goes on at once with
        the steering input still waiting."""
        path = f"{URL}/api/session/{SESSION}/interrupt?resume=true"
        http = FakeHttpClient(replies={("POST", path): {"interrupted": True}})
        engine(http).cut_in(SESSION)
        assert [(m, u) for m, u, _ in http.requests] == [("POST", path)]

    def test_stopping_interrupts_the_session(self) -> None:
        path = f"{URL}/api/session/{SESSION}/interrupt"
        http = FakeHttpClient(replies={("POST", path): {"interrupted": True}})
        engine(http).stop(SESSION)
        assert http.requests == [("POST", path, None)]

    def test_switching_model_names_it_on_the_session(self) -> None:
        path = f"{URL}/api/session/{SESSION}/model"
        http = FakeHttpClient(replies={("POST", path): {"data": {}}})
        engine(http).switch_model(SESSION, ModelRef("openai", "gpt-5.5"))
        assert http.requests == [
            ("POST", path, {"model": {"providerID": "openai", "id": "gpt-5.5"}})
        ]

    def test_a_chosen_effort_level_is_named_on_the_session(self) -> None:
        """opencode keeps the variant in the session's model reference, and
        uses it from the next model call."""
        path = f"{URL}/api/session/{SESSION}/model"
        http = FakeHttpClient(replies={("POST", path): {"data": {}}})
        engine(http).switch_model(SESSION, ModelRef("openai", "gpt-6.2-sol", "high"))
        assert posted(http) == {
            "model": {
                "providerID": "openai",
                "id": "gpt-6.2-sol",
                "variant": "high",
            }
        }

    def test_a_tool_server_is_attached_afresh_for_a_folder(self) -> None:
        """opencode 2.0 keeps tool servers per folder: one attached at home is
        not there for a session in a Project."""
        where = "location%5Bdirectory%5D=%2Fhome%2Ftester%2FCode%2Fpomodoro"
        path = f"{URL}/api/experimental/mcp/osiris?{where}"
        http = FakeHttpClient(replies={("DELETE", path): None, ("PUT", path): None})
        engine(http).attach_tools(
            "osiris",
            ["python3", "/srv/tool_server.py"],
            Path("/home/tester/Code/pomodoro"),
        )
        assert http.requests == [
            ("DELETE", path, None),
            (
                "PUT",
                path,
                {
                    "config": {
                        "type": "local",
                        "command": ["python3", "/srv/tool_server.py"],
                    }
                },
            ),
        ]

    def test_attaching_a_tool_server_never_registered_before_works(self) -> None:
        where = "location%5Bdirectory%5D=%2Fhome%2Ftester"
        path = f"{URL}/api/experimental/mcp/osiris?{where}"
        http = FakeHttpClient(replies={("PUT", path): None})
        engine(http).attach_tools(
            "osiris", ["python3", "/srv/tool_server.py"], Path("/home/tester")
        )
        assert http.requests[-1][0] == "PUT"

    def test_answering_a_request_the_engine_already_withdrew_is_not_an_error(
        self,
    ) -> None:
        """opencode withdraws a step's other requests when one is rejected."""
        engine(FakeHttpClient()).reply(SESSION, "per_2", Reply.REJECT, "no")

    def test_a_tool_servers_requests_name_the_server_and_tool(self) -> None:
        """As opencode 2.0.32 does: ``tools.osiris.apply_theme`` in its code
        mode asks for ``osiris_apply_theme``."""
        assert engine(FakeHttpClient()).action("osiris", "apply_theme") == (
            "osiris_apply_theme"
        )

    @pytest.mark.parametrize(
        ("answer", "decision"),
        [(Reply.ONCE, "once"), (Reply.ALWAYS, "always"), (Reply.REJECT, "reject")],
    )
    def test_a_tool_request_is_answered_once_always_or_rejected(
        self, answer: Reply, decision: str
    ) -> None:
        path = f"{URL}/api/session/{SESSION}/permission/per_1/reply"
        http = FakeHttpClient(replies={("POST", path): None})
        engine(http).reply(SESSION, "per_1", answer, "why")
        assert http.requests == [
            ("POST", path, {"decision": decision, "message": "why"})
        ]

    def test_a_form_is_answered_with_a_value_for_each_field(self) -> None:
        """A multiselect field takes a list; opencode's form reply."""
        path = f"{URL}/api/session/{SESSION}/form/frm_1/reply"
        http = FakeHttpClient(replies={("POST", path): None})
        engine(http).answer_form(
            SESSION, "frm_1", {"q0": "Deep dusk", "q1": ("Wallpaper",)}
        )
        assert http.requests == [
            ("POST", path, {"answer": {"q0": "Deep dusk", "q1": ["Wallpaper"]}})
        ]

    @pytest.mark.parametrize("status", [404, 409])
    def test_answering_a_form_the_engine_already_closed_is_not_an_error(
        self, status: int
    ) -> None:
        """A stop cancels the form, settling it (409), and a form long gone is
        not found (404); either way nothing waits on the reply."""
        path = f"{URL}/api/session/{SESSION}/form/frm_2/reply"
        http = FakeHttpClient(replies={("POST", path): HttpError(status, "closed")})
        engine(http).answer_form(SESSION, "frm_2", {"q0": "Deep dusk"})


class TestGoingBack:
    STAGE = f"{URL}/api/session/{SESSION}/revert/stage"
    PATCH = "--- a/y.txt\n+++ /dev/null\n@@ -1 +0,0 @@\n-y\n"

    def test_going_back_stages_the_engines_revert_and_names_what_it_restores(
        self,
    ) -> None:
        """As opencode 2.2.4 does: staging puts the files back at once and
        lists each, with the snapshot it restored from."""
        reply = {
            "data": {
                "messageID": "msg_2",
                "snapshot": "116a7001",
                "files": [
                    {
                        "file": "y.txt",
                        "patch": self.PATCH,
                        "additions": 0,
                        "deletions": 1,
                        "status": "deleted",
                    }
                ],
            }
        }
        http = FakeHttpClient(replies={("POST", self.STAGE): reply})
        staged = engine(http).revert(SESSION, "msg_2")
        assert http.requests == [
            ("POST", self.STAGE, {"messageID": "msg_2", "files": True})
        ]
        assert staged == Revert(
            files=(FileChange("y.txt", "deleted", 0, 1, self.PATCH),),
            restorable=True,
        )

    def test_a_staged_revert_is_kept_or_cancelled(self) -> None:
        """Kept, it drops the later questions; cancelled, the files return."""
        commit = f"{URL}/api/session/{SESSION}/revert/commit"
        clear = f"{URL}/api/session/{SESSION}/revert"
        http = FakeHttpClient(replies={("POST", commit): None, ("DELETE", clear): None})
        engine(http).keep_revert(SESSION)
        engine(http).cancel_revert(SESSION)
        assert [(m, u) for m, u, _ in http.requests] == [
            ("POST", commit),
            ("DELETE", clear),
        ]

    def test_outside_a_git_repository_the_files_cannot_be_restored(self) -> None:
        """As opencode 2.2.4 does there: no snapshot, and no files, even though
        the question changed some."""
        reply = {"data": {"messageID": "msg_2", "files": []}}
        http = FakeHttpClient(replies={("POST", self.STAGE): reply})
        assert engine(http).revert(SESSION, "msg_2") == Revert((), restorable=False)


class TestEvents:
    def events(self, *recorded: dict[str, object]) -> list[object]:
        http = FakeHttpClient(
            streams={f"{URL}/api/event": stream(*recorded)},
            replies={("GET", f"{URL}/api/session/{SESSION}"): {"data": {}}},
        )
        return list(engine(http).events())

    def test_an_answer_streams_as_text_then_names_its_model_and_tokens(self) -> None:
        assert self.events(*ANSWER) == [
            Text(SESSION, "hello "),
            Text(SESSION, "there"),
            Answered(
                SESSION,
                ModelRef("opencode", "big-pickle"),
                Tokens(
                    input=148, output=11, reasoning=79, cache_read=4004, cache_write=0
                ),
                cost=0.0,
            ),
            Finished(SESSION),
        ]

    def test_an_answer_names_the_effort_level_it_used(self) -> None:
        started, *rest = ANSWER[2:]
        data = {**started["data"], "model": {**PICKLE, "variant": "high"}}
        events = self.events({**started, "data": data}, *rest)
        assert [e.model for e in events if isinstance(e, Answered)] == [
            ModelRef("opencode", "big-pickle", "high")
        ]

    def test_every_tool_call_is_reported_and_a_permission_becomes_a_request(
        self,
    ) -> None:
        assert self.events(*TOOL) == [
            ToolCalled(
                SESSION,
                "bc9122d7",
                {"command": "ls /etc"},
                executed=False,
                fields=ActionFields(command="ls /etc"),
            ),
            ToolRequested(
                SESSION,
                "per_14b99bc5a001drhmJZhNc5wHRG",
                Action.COMMAND,
                ("ls /etc",),
                patterns=("ls *",),
            ),
        ]

    def test_a_tool_call_carries_the_name_its_input_started_with(self) -> None:
        """As opencode 2.2.4 does: the name comes first, on its own event, so
        a call the rules allow without asking can still be shown."""
        started = {
            "type": "session.tool.input.started",
            "data": {"sessionID": SESSION, "id": "c1", "name": "read"},
        }
        called = {
            "type": "session.tool.called",
            "data": {
                "sessionID": SESSION,
                "id": "c1",
                "input": {"path": "/etc/hostname"},
                "executed": False,
            },
        }
        assert self.events(started, called) == [
            ToolCalled(
                SESSION,
                "c1",
                {"path": "/etc/hostname"},
                False,
                "read",
                ActionFields(path="/etc/hostname"),
            )
        ]

    @pytest.mark.parametrize(
        ("tool", "action"),
        [
            ("read", Action.READ),
            ("edit", Action.EDIT),
            ("write", Action.EDIT),
            ("patch", Action.EDIT),
            ("apply_patch", Action.EDIT),
            ("list", Action.LIST),
            ("glob", Action.FIND),
            ("grep", Action.SEARCH),
            ("webfetch", Action.FETCH),
            ("websearch", Action.SEARCH_WEB),
            ("web_search", Action.SEARCH_WEB),
            ("shell", Action.COMMAND),
            ("bash", Action.COMMAND),
            ("external_directory", Action.OUTSIDE_FOLDER),
            ("subagent", Action.SUBAGENT),
            ("todowrite", Action.TASKS),
            ("question", Action.QUESTION),
            ("skill", Action.SKILL),
            ("osiris_apply_theme", "osiris_apply_theme"),
            ("github_create_issue", "github_create_issue"),
        ],
    )
    def test_a_tool_is_named_as_osiris_names_its_action(
        self, tool: str, action: str
    ) -> None:
        """Osiris owns the action names (ADR 0021): opencode's 1.x and 2.0
        names, and its several edit tools, become one action each, while
        Osiris's own tools keep theirs."""
        started = {
            "type": "session.tool.input.started",
            "data": {"sessionID": SESSION, "id": "c1", "name": tool},
        }
        called = {
            "type": "session.tool.called",
            "data": {"sessionID": SESSION, "id": "c1", "input": {}, "executed": False},
        }
        asked = {
            "type": "permission.asked",
            "data": {
                "id": "per_1",
                "sessionID": SESSION,
                "action": tool,
                "resources": [],
            },
        }

        [call, request] = self.events(started, called, asked)

        assert isinstance(call, ToolCalled)
        assert isinstance(request, ToolRequested)
        assert (call.name, request.action) == (action, action)

    def test_a_permission_names_the_tool_call_it_is_for(self) -> None:
        """As opencode 2.2.4 does: ``source.id`` is the call's id."""
        asked = {
            "type": "permission.asked",
            "data": {
                "id": "per_1",
                "sessionID": SESSION,
                "action": "read",
                "resources": ["/etc/hostname"],
                "source": {"type": "tool", "messageID": STEP, "id": "call_d376"},
            },
        }
        assert self.events(asked) == [
            ToolRequested(SESSION, "per_1", "read", ("/etc/hostname",), "call_d376")
        ]

    def test_the_question_tool_asks_the_person_through_a_form(self) -> None:
        """As opencode 2.4.1 does: its question tool opens a form, a field for
        each question, and waits until the form is answered."""
        created = {
            "type": "form.created",
            "data": {
                "form": {
                    "id": "frm_1",
                    "sessionID": SESSION,
                    "title": "Questions",
                    "metadata": {"kind": "question"},
                    "fields": [
                        {
                            "key": "q0",
                            "title": "Mood",
                            "description": "Which dusk should it be?",
                            "type": "string",
                            "options": [
                                {
                                    "value": "Soft violet",
                                    "label": "Soft violet",
                                    "description": "Pale lilac and grey",
                                },
                                {"value": "Deep dusk", "label": "Deep dusk"},
                            ],
                            "custom": True,
                        },
                        {
                            "key": "q1",
                            "title": "Extras",
                            "description": "What else should change?",
                            "type": "multiselect",
                            "options": [{"value": "Wallpaper", "label": "Wallpaper"}],
                        },
                    ],
                }
            },
        }
        assert self.events(created) == [
            FormAsked(
                SESSION,
                "frm_1",
                (
                    FormField(
                        "q0",
                        "Mood",
                        "Which dusk should it be?",
                        (
                            Choice("Soft violet", "Soft violet", "Pale lilac and grey"),
                            Choice("Deep dusk", "Deep dusk"),
                        ),
                        custom=True,
                    ),
                    FormField(
                        "q1",
                        "Extras",
                        "What else should change?",
                        (Choice("Wallpaper", "Wallpaper"),),
                        multiple=True,
                    ),
                ),
            )
        ]

    def test_a_tool_that_ran_gives_back_its_output_and_exit_status(self) -> None:
        """As opencode 2.2.4 reports a shell command that ran."""
        ran = {
            "type": "session.tool.success",
            "data": {
                "sessionID": SESSION,
                "id": "call_e29c",
                "content": [{"type": "text", "text": "NetworkManager\nUPower\n"}],
                "metadata": {"status": "completed", "truncated": False, "exit": 0},
                "executed": False,
            },
        }
        assert self.events(ran) == [
            ToolFinished(SESSION, "call_e29c", "NetworkManager\nUPower\n", exit=0)
        ]

    def test_a_picture_a_tool_gave_back_comes_with_its_bytes(self) -> None:
        """As opencode 2.2.4 reports its read tool on a picture: a data URI
        with the path as its name. A PDF it read is not a picture to show."""
        png = b"\x89PNG\r\n\x1a\n picture"
        read = {
            "type": "session.tool.success",
            "data": {
                "sessionID": SESSION,
                "id": "call_r34d",
                "content": [
                    {"type": "text", "text": "Image read successfully"},
                    {
                        "type": "file",
                        "uri": "data:image/png;base64,"
                        + base64.b64encode(png).decode(),
                        "mime": "image/png",
                        "name": "/home/test/shot.png",
                    },
                    {
                        "type": "file",
                        "uri": "data:application/pdf;base64,JVBERi0=",
                        "mime": "application/pdf",
                        "name": "/home/test/notes.pdf",
                    },
                ],
                "executed": False,
            },
        }
        assert self.events(read) == [
            ToolFinished(
                SESSION,
                "call_r34d",
                "Image read successfully",
                pictures=(ToolPicture("image/png", "shot.png", png),),
            )
        ]

    @pytest.mark.parametrize(
        "uri",
        (
            "media:3b1f",
            "data:image/png;base64,not base64!",
            "data:image/jpeg;base64,iVBORw0KGgo=",
        ),
    )
    def test_a_picture_not_given_inline_as_itself_is_left_out(self, uri: str) -> None:
        """Written after the code: a blob reference, broken data, and data
        that says another kind than the part does."""
        read = {
            "type": "session.tool.success",
            "data": {
                "sessionID": SESSION,
                "id": "call_r34d",
                "content": [
                    {"type": "text", "text": "Image read successfully"},
                    {"type": "file", "uri": uri, "mime": "image/png"},
                ],
                "executed": False,
            },
        }
        assert self.events(read) == [
            ToolFinished(SESSION, "call_r34d", "Image read successfully")
        ]

    def test_a_subagent_gives_back_its_answer_without_the_engines_wrapper(
        self,
    ) -> None:
        """As opencode 2.2.4 reports the reviewer's answer: the child session's
        reply, wrapped in a tag naming it."""
        answered = {
            "type": "session.tool.success",
            "data": {
                "sessionID": SESSION,
                "id": "call_DL72",
                "content": [
                    {
                        "type": "text",
                        "text": '<subagent sessionID="ses_child" state="completed">\n'
                        "Verdict: pass - It works.\n\n## Spec\nNothing found.\n"
                        "</subagent>",
                    }
                ],
                "metadata": {"sessionID": "ses_child", "status": "completed"},
                "executed": False,
            },
        }
        assert self.events(answered) == [
            ToolFinished(
                SESSION,
                "call_DL72",
                "Verdict: pass - It works.\n\n## Spec\nNothing found.",
            )
        ]

    def test_a_tool_that_failed_says_why(self) -> None:
        failed = {
            "type": "session.tool.failed",
            "data": {
                "sessionID": SESSION,
                "id": "call_d376",
                "error": {"type": "unknown", "message": "File not found"},
                "executed": False,
            },
        }
        assert self.events(failed) == [
            ToolFinished(SESSION, "call_d376", "", error="File not found")
        ]

    def test_a_permission_carries_the_patterns_that_would_allow_it_again(
        self,
    ) -> None:
        """As opencode 2.2.4 does: ``save`` holds them, ``ls *`` for ``ls /etc``."""
        asked = {
            "type": "permission.asked",
            "data": {
                "id": "per_1",
                "sessionID": SESSION,
                "action": "shell",
                "resources": ["ls /etc", "head -3"],
                "save": ["ls *", "head *"],
            },
        }
        (request,) = self.events(asked)
        assert isinstance(request, ToolRequested)
        assert request.patterns == ("ls *", "head *")

    def test_a_waiting_message_that_reaches_the_model_is_delivered(self) -> None:
        delivered = {
            "type": "session.inbox.delivered",
            "data": {"sessionID": SESSION, "inboxID": "msg_1"},
        }
        assert self.events(delivered) == [Delivered(SESSION, "msg_1")]

    def test_a_refusal_is_a_failure_carrying_the_engines_message(self) -> None:
        assert self.events(FREE_TIER_REFUSAL) == [
            Failed(
                SESSION, "OpenCode's free tier can only be used from within OpenCode."
            )
        ]

    def test_an_interrupted_run_is_stopped(self) -> None:
        interrupted = {
            "type": "session.execution.interrupted",
            "data": {"sessionID": SESSION},
        }
        assert self.events(interrupted) == [Stopped(SESSION)]


class TestHistory:
    def test_session_list_supplies_models_without_reading_messages(self) -> None:
        base = {
            "location": {"directory": "/home/tester"},
            "metadata": {"osiris": "harness"},
            "time": {"updated": 1000},
        }
        model = {"providerID": "openai", "id": "gpt-5", "variant": "high"}
        rows = [{**base, "id": "a", "model": model}, {**base, "id": "b"}]
        url = f"{URL}/api/session?limit=200"
        http = FakeHttpClient(replies={("GET", url): {"data": rows}})
        pasts = engine(http).conversations()
        assert [p.model for p in pasts] == [ModelRef("openai", "gpt-5", "high"), None]
        assert http.requests == [("GET", url, None)]

    def test_the_harnesss_sessions_are_marked_as_its_own(self) -> None:
        http = FakeHttpClient(
            replies={("POST", f"{URL}/api/session"): {"data": {"id": SESSION}}}
        )
        engine(http).start()
        _, _, body = http.requests[0]
        assert isinstance(body, dict)
        assert body["metadata"] == {"osiris": "harness"}

    def test_a_session_is_renamed(self) -> None:
        path = f"{URL}/api/session/{SESSION}"
        http = FakeHttpClient(replies={("PATCH", path): {"data": {}}})
        engine(http).rename(SESSION, "Make me a calm theme")
        assert http.requests == [("PATCH", path, {"title": "Make me a calm theme"})]

    def test_past_conversations_are_the_harnesss_sessions_newest_first(self) -> None:
        def session(sid: str, title: str, folder: str, updated: int, mine: bool):
            return {
                "id": sid,
                "title": title,
                "location": {"directory": folder},
                "time": {"created": updated - 10, "updated": updated},
                **({"metadata": {"osiris": "harness"}} if mine else {}),
            }

        http = FakeHttpClient(
            replies={
                ("GET", f"{URL}/api/session?limit=200"): {
                    "data": [
                        session("ses_a", "Calm theme", "/home/tester", 1000, True),
                        session("ses_tui", "refactor", "/home/tester/x", 3000, False),
                        session(
                            "ses_b",
                            "Pomodoro",
                            "/home/tester/Code/pomodoro",
                            2000,
                            True,
                        ),
                    ]
                }
            }
        )
        assert engine(http).conversations() == [
            Past("ses_b", "Pomodoro", Path("/home/tester/Code/pomodoro"), 2.0),
            Past("ses_a", "Calm theme", Path("/home/tester"), 1.0),
        ]

    def test_a_subagents_session_is_no_conversation_of_its_own(self) -> None:
        """As opencode 2.2.4 lists the reviewer's: a child of the session that
        asked it, carrying the Harness's mark."""
        http = FakeHttpClient(
            replies={
                ("GET", f"{URL}/api/session?limit=200"): {
                    "data": [
                        {
                            "id": "ses_child",
                            "parentID": "ses_a",
                            "agent": "reviewer",
                            "title": "Review coin-flip",
                            "location": {"directory": "/home/tester"},
                            "time": {"created": 990, "updated": 1000},
                            "metadata": {"osiris": "harness"},
                        }
                    ]
                }
            }
        )
        assert engine(http).conversations() == []

    def test_a_past_conversation_is_rebuilt_from_its_messages(self) -> None:
        model = {"id": "gpt-6.1-sol", "providerID": "openai"}
        http = FakeHttpClient(
            replies={
                (
                    "GET",
                    f"{URL}/api/session/{SESSION}/message?limit=200&order=asc",
                ): {
                    "data": [
                        {"id": "m1", "type": "user", "text": "make a timer"},
                        {
                            "id": "m2",
                            "type": "assistant",
                            "model": model,
                            "content": [{"type": "tool", "name": "read"}],
                        },
                        {"id": "m3", "text": "Instructions from: AGENTS.md"},
                        {
                            "id": "m4",
                            "type": "assistant",
                            "model": model,
                            "content": [{"type": "text", "text": "Made it."}],
                        },
                        {"id": "m5", "type": "idle"},
                        {"id": "m6", "type": "user", "text": "thanks"},
                    ]
                }
            }
        )
        assert engine(http).history(SESSION) == [
            PastTurn(
                "make a timer", "Made it.", ModelRef("openai", "gpt-6.1-sol"), "m1"
            ),
            PastTurn("thanks", "", None, "m6"),
        ]

    def test_a_past_answer_finished_when_its_last_step_did(self) -> None:
        """The last step may be a tool call with nothing to say."""
        model = {"id": "gpt-6.1-sol", "providerID": "openai"}
        http = FakeHttpClient(
            replies={
                (
                    "GET",
                    f"{URL}/api/session/{SESSION}/message?limit=200&order=asc",
                ): {
                    "data": [
                        {"id": "m1", "type": "user", "text": "make a timer"},
                        {
                            "id": "m2",
                            "type": "assistant",
                            "model": model,
                            "time": {"created": 1000, "completed": 2000},
                            "content": [{"type": "text", "text": "Made it."}],
                        },
                        {
                            "id": "m3",
                            "type": "assistant",
                            "model": model,
                            "time": {"created": 3000, "completed": 5000},
                            "content": [{"type": "tool", "name": "read"}],
                        },
                    ]
                }
            }
        )
        assert engine(http).history(SESSION)[0].finished == 5.0

    def test_a_past_answer_never_finished_keeps_when_it_began(self) -> None:
        http = FakeHttpClient(
            replies={
                (
                    "GET",
                    f"{URL}/api/session/{SESSION}/message?limit=200&order=asc",
                ): {
                    "data": [
                        {"id": "m1", "type": "user", "text": "make a timer"},
                        {
                            "id": "m2",
                            "type": "assistant",
                            "time": {"created": 3000},
                            "content": [{"type": "text", "text": "Mak"}],
                        },
                    ]
                }
            }
        )
        assert engine(http).history(SESSION)[0].finished == 3.0

    def test_a_question_with_no_answer_keeps_when_it_was_asked(self) -> None:
        http = FakeHttpClient(
            replies={
                (
                    "GET",
                    f"{URL}/api/session/{SESSION}/message?limit=200&order=asc",
                ): {
                    "data": [
                        {
                            "id": "m1",
                            "type": "user",
                            "text": "make a timer",
                            "time": {"created": 4000},
                        },
                    ]
                }
            }
        )
        assert engine(http).history(SESSION)[0].finished == 4.0

    def test_a_past_answer_keeps_each_steps_text_its_own_paragraph(self) -> None:
        """Each step of an answer is a message of its own; read live, a new
        step starts a new paragraph, and so it does when reopened (#225)."""
        model = {"id": "gpt-6.1-sol", "providerID": "openai"}
        http = FakeHttpClient(
            replies={
                (
                    "GET",
                    f"{URL}/api/session/{SESSION}/message?limit=200&order=asc",
                ): {
                    "data": [
                        {"id": "m1", "type": "user", "text": "make a habit tracker"},
                        {
                            "id": "m2",
                            "type": "assistant",
                            "model": model,
                            "content": [
                                {"type": "text", "text": "so your progress persists."},
                                {"type": "tool", "name": "bash"},
                            ],
                        },
                        {
                            "id": "m3",
                            "type": "assistant",
                            "model": model,
                            "content": [{"type": "text", "text": "The tests pass."}],
                        },
                    ]
                }
            }
        )
        assert engine(http).history(SESSION)[0].answer == (
            "so your progress persists.\n\nThe tests pass."
        )

    def test_sessions_from_before_the_harness_marked_its_own_are_adopted(
        self,
    ) -> None:
        old = {
            "id": "ses_old",
            "title": "Osiris Harness",
            "location": {"directory": "/home/tester"},
            "time": {"created": 1, "updated": 5000},
        }
        empty = {**old, "id": "ses_empty", "time": {"created": 1, "updated": 4000}}
        first = "&order=asc"
        http = FakeHttpClient(
            replies={
                ("GET", f"{URL}/api/session?limit=200"): {"data": [old, empty]},
                ("GET", f"{URL}/api/session/ses_old/message?limit=200{first}"): {
                    "data": [{"id": "m1", "type": "user", "text": "Which kernel?"}]
                },
                ("GET", f"{URL}/api/session/ses_empty/message?limit=200{first}"): {
                    "data": []
                },
                ("PATCH", f"{URL}/api/session/ses_old"): {"data": {}},
            }
        )
        assert engine(http).conversations() == [
            Past("ses_old", "Which kernel?", Path("/home/tester"), 5.0)
        ]
        assert (
            "PATCH",
            f"{URL}/api/session/ses_old",
            {"title": "Which kernel?", "metadata": {"osiris": "harness"}},
        ) in http.requests

    def test_a_long_conversation_is_read_page_by_page(self) -> None:
        def page(start: int, count: int) -> list[dict[str, object]]:
            return [
                {"id": f"m{i}", "type": "user", "text": f"question {i}"}
                for i in range(start, start + count)
            ]

        base = f"{URL}/api/session/{SESSION}/message"
        http = FakeHttpClient(
            replies={
                ("GET", f"{base}?limit=200&order=asc"): {
                    "data": page(0, 200),
                    "cursor": {"next": "two", "previous": None},
                },
                ("GET", f"{base}?limit=200&cursor=two"): {
                    "data": page(200, 3),
                    "cursor": {"next": "three", "previous": "one"},
                },
            }
        )
        turns = engine(http).history(SESSION)
        assert len(turns) == 203
        assert turns[-1].question == "question 202"

    def test_a_session_is_moved_into_a_folder(self) -> None:
        path = f"{URL}/api/session/{SESSION}/move"
        http = FakeHttpClient(replies={("POST", path): None})
        engine(http).move(SESSION, Path("/home/tester/Code/pomodoro"))
        assert http.requests == [
            ("POST", path, {"directory": "/home/tester/Code/pomodoro"})
        ]

    def test_a_conversation_is_as_recent_as_its_last_work_not_its_last_rename(
        self,
    ) -> None:
        renamed = {
            "id": "ses_a",
            "title": "Old work",
            "location": {"directory": "/home/tester"},
            "time": {"created": 1000, "updated": 9000, "idle": 2000},
            "metadata": {"osiris": "harness"},
        }
        recent = {**renamed, "id": "ses_b", "title": "Recent work"}
        recent["time"] = {"created": 3000, "updated": 4000, "idle": 4000}
        http = FakeHttpClient(
            replies={
                ("GET", f"{URL}/api/session?limit=200"): {"data": [renamed, recent]}
            }
        )
        assert [p.title for p in engine(http).conversations()] == [
            "Recent work",
            "Old work",
        ]

    def test_archiving_marks_a_session_and_hides_it_from_the_history(self) -> None:
        path = f"{URL}/api/session/{SESSION}"
        http = FakeHttpClient(replies={("PATCH", path): {"data": {}}})
        engine(http).archive(SESSION)
        assert http.requests == [
            ("PATCH", path, {"metadata": {"osiris": "harness", "archived": True}})
        ]
        archived = {
            "id": "ses_x",
            "title": "Old",
            "location": {"directory": "/home/tester"},
            "time": {"created": 1, "updated": 2},
            "metadata": {"osiris": "harness", "archived": True},
        }
        http = FakeHttpClient(
            replies={("GET", f"{URL}/api/session?limit=200"): {"data": [archived]}}
        )
        assert engine(http).conversations() == []

    def test_deleting_a_session(self) -> None:
        path = f"{URL}/api/session/{SESSION}"
        http = FakeHttpClient(replies={("DELETE", path): None})
        engine(http).delete(SESSION)
        assert http.requests == [("DELETE", path, None)]

    def test_a_session_says_which_folder_it_runs_in(self) -> None:
        path = f"{URL}/api/session/{SESSION}"
        http = FakeHttpClient(
            replies={
                ("GET", path): {
                    "data": {"location": {"directory": "/home/tester/Code/pomodoro"}}
                }
            }
        )
        assert engine(http).where(SESSION) == Path("/home/tester/Code/pomodoro")


class TestOffered:
    def test_the_skills_in_a_folder_are_offered_with_their_descriptions(
        self,
    ) -> None:
        where = "location%5Bdirectory%5D=%2Fhome%2Ftester%2FCode%2Ftimer"
        skill = {
            "id": "review",
            "name": "review",
            "description": "Review the changes",
            "path": "/home/tester/.config/opencode/skills/review/SKILL.md",
            "content": "...",
        }
        http = FakeHttpClient(
            replies={("GET", f"{URL}/api/skill?{where}"): {"data": [skill]}}
        )
        offered = engine(http).skills(Path("/home/tester/Code/timer"))
        assert offered == [Entry("skill", "review", "review", "Review the changes")]

    def test_a_skill_is_typed_by_its_id_not_its_display_name(self) -> None:
        """The Engine names a skill "OpenCode" for show; /opencode loads it."""
        where = "location%5Bdirectory%5D=%2Fhome%2Ftester"
        skill = {"id": "opencode", "name": "OpenCode", "path": "/x", "content": ""}
        http = FakeHttpClient(
            replies={("GET", f"{URL}/api/skill?{where}"): {"data": [skill]}}
        )
        offered = engine(http).skills(Path("/home/tester"))
        assert offered == [Entry("skill", "opencode", "opencode", "")]


class TestConnectors:
    WHERE = "location%5Bdirectory%5D=%2Fhome%2Ftester"

    def test_each_servers_state_is_read_with_its_reason(self) -> None:
        from thoth.connectors import State

        servers = [
            {"name": "wiki", "status": {"status": "failed", "error": "refused"}},
            {"name": "files", "status": {"status": "connected"}},
            {
                "name": "tracker",
                "status": {"status": "needs_auth", "error": "sign in"},
                "integrationID": "mcp-tracker",
            },
        ]
        http = FakeHttpClient(
            replies={("GET", f"{URL}/api/mcp?{self.WHERE}"): {"data": servers}}
        )
        assert engine(http).connector_states(Path("/home/tester")) == {
            "wiki": State("failed", "refused"),
            "files": State("connected"),
            "tracker": State("needs_auth", "sign in", "mcp-tracker"),
        }

    @pytest.mark.parametrize(
        ("servers", "running"),
        [
            ([{"name": "osiris", "status": {"status": "connected"}}], True),
            ([{"name": "osiris", "status": {"status": "pending"}}], True),
            ([{"name": "osiris", "status": {"status": "failed"}}], False),
            ([{"name": "wiki", "status": {"status": "connected"}}], False),
        ],
    )
    def test_tools_run_in_a_folder_only_while_their_server_is_up(
        self, servers: list[dict[str, object]], running: bool
    ) -> None:
        """An idle folder is unloaded after experimental.location_idle_timeout,
        and opencode loads it again with only the servers in its config."""
        http = FakeHttpClient(
            replies={("GET", f"{URL}/api/mcp?{self.WHERE}"): {"data": servers}}
        )
        assert engine(http).has_tools("osiris", Path("/home/tester")) is running

    def test_the_servers_resources_are_offered_by_name(self) -> None:
        catalog = {
            "resources": [
                {
                    "server": "wiki",
                    "name": "Home page",
                    "uri": "wiki://home",
                    "description": "The wiki's front page",
                },
                {"server": "files", "name": "notes.txt", "uri": "file:///n.txt"},
            ],
            "templates": [],
        }
        http = FakeHttpClient(
            replies={("GET", f"{URL}/api/mcp/resource?{self.WHERE}"): {"data": catalog}}
        )
        assert engine(http).resources(Path("/home/tester")) == [
            Entry(
                "resource", "wiki://home", "Home page", "wiki: The wiki's front page"
            ),
            Entry("resource", "file:///n.txt", "notes.txt", "files"),
        ]

    def test_a_picked_resource_goes_as_an_attachment_by_its_own_uri(self) -> None:
        path = f"{URL}/api/session/{SESSION}/prompt"
        http = FakeHttpClient(replies={("POST", path): {"data": {"id": "msg_1"}}})
        home = Entry("resource", "wiki://home", "Home page", "wiki")
        engine(http).send(
            SESSION, Question("see @Home page", (Reference(home, 4, 14),))
        )
        _, _, body = http.requests[0]
        assert isinstance(body, dict)
        assert body["files"] == [
            {
                "uri": "wiki://home",
                "name": "Home page",
                "mention": {"start": 4, "end": 14, "text": "@Home page"},
            }
        ]

    def test_a_picked_server_is_named_in_the_text_and_attaches_nothing(self) -> None:
        path = f"{URL}/api/session/{SESSION}/prompt"
        http = FakeHttpClient(replies={("POST", path): {"data": {"id": "msg_1"}}})
        wiki = Entry("connector", "wiki", "wiki", "")
        engine(http).send(SESSION, Question("ask @wiki", (Reference(wiki, 4, 9),)))
        assert http.requests == [("POST", path, {"text": "ask @wiki"})]


class TestContext:
    def test_what_fills_the_context_is_sized_by_kind_with_the_tokens_in_use(
        self,
    ) -> None:
        from thoth.context import ContextUse

        messages = [
            {"type": "system", "text": "i" * 400},
            {"type": "user", "text": "q" * 40},
            {
                "type": "assistant",
                "content": [
                    {"type": "tool", "name": "read", "state": {"output": "x" * 70}},
                    {"type": "text", "text": "a" * 80},
                ],
                "tokens": {
                    "input": 2675,
                    "output": 37,
                    "reasoning": 0,
                    "cache": {"read": 8448, "write": 0},
                },
            },
            {"type": "idle", "outcome": "succeeded"},
        ]
        path = f"{URL}/api/session/{SESSION}/context"
        http = FakeHttpClient(replies={("GET", path): {"data": messages}})
        use = engine(http).context_use(SESSION)
        assert use == ContextUse(
            # About four characters a token; a tool call by all it carries.
            {"instructions": 100, "questions": 10, "answers": 20, "tools": 31},
            used=11_160,
        )

    def test_an_answer_without_token_counts_is_sized_but_counts_no_tokens(
        self,
    ) -> None:
        """An answer that was stopped has no token counts of its own."""
        messages = [
            {
                "type": "assistant",
                "content": [{"type": "text", "text": "a" * 40}],
                "tokens": {"input": 100, "output": 5, "reasoning": 0, "cache": {}},
            },
            {"type": "assistant", "content": [{"type": "text", "text": "b" * 40}]},
        ]
        path = f"{URL}/api/session/{SESSION}/context"
        http = FakeHttpClient(replies={("GET", path): {"data": messages}})
        use = engine(http).context_use(SESSION)
        assert use.used == 105
        assert use.sizes["answers"] == 20


class TestSkills:
    def test_each_skill_comes_with_where_it_was_found_and_what_it_says(self) -> None:
        from thoth.skill_rules import SkillInfo

        where = "location%5Bdirectory%5D=%2Fhome%2Ftester"
        skill = {
            "id": "review",
            "name": "Review",
            "description": "Review a change",
            "path": "/home/tester/.config/opencode/skills/review/SKILL.md",
            "content": "# Review\nRead the diff.",
        }
        http = FakeHttpClient(
            replies={("GET", f"{URL}/api/skill?{where}"): {"data": [skill]}}
        )
        assert engine(http).skill_details(Path("/home/tester")) == [
            SkillInfo(
                "review",
                "Review",
                "Review a change",
                "/home/tester/.config/opencode/skills/review/SKILL.md",
                "# Review\nRead the diff.",
            )
        ]


class TestSavedRules:
    def test_each_rule_saved_by_always_allow_comes_with_its_project(self) -> None:
        from thoth.saved_rules import SavedRule

        rule = {
            "id": "rule_1",
            "projectID": "prj_1",
            "action": "bash",
            "resource": "npm *",
            "time": {"created": 1, "updated": 1},
        }
        project = {
            "id": "prj_1",
            "canonical": "/home/tester/Code/timer",
            "time": {},
            "sandboxes": [],
        }
        http = FakeHttpClient(
            replies={
                ("GET", f"{URL}/api/permission/saved"): {"data": [rule]},
                ("GET", f"{URL}/api/project"): [project],
            }
        )
        assert engine(http).saved_rules() == [
            SavedRule(
                "rule_1", Action.COMMAND, "npm *", Path("/home/tester/Code/timer")
            )
        ]

    def test_a_saved_rule_is_removed_by_its_id(self) -> None:
        path = f"{URL}/api/permission/saved/rule_1"
        http = FakeHttpClient(replies={("DELETE", path): None})
        engine(http).remove_saved_rule("rule_1")
        assert http.requests == [("DELETE", path, None)]


def waiting_in(
    requests: list[dict[str, object]], forms: list[dict[str, object]]
) -> FakeHttpClient:
    """opencode's lists of a session's open permission requests and forms."""
    session = f"{URL}/api/session/{SESSION}"
    return FakeHttpClient(
        replies={
            ("GET", f"{session}/permission"): {"data": requests},
            ("GET", f"{URL}/api/session/active"): {"data": {}},
            ("GET", f"{session}/form"): {"data": forms},
        }
    )


class TestWaiting:
    def test_requests_still_waiting_in_a_session_are_read_as_asked(self) -> None:
        waiting = {
            "id": "per_1",
            "sessionID": SESSION,
            "action": "bash",
            "resources": ["ls /etc"],
            "save": ["ls *"],
            "source": {"type": "tool", "messageID": "msg_1", "id": "call_1"},
        }
        http = waiting_in([waiting], [])
        assert engine(http).waiting(SESSION) == [
            ToolRequested(
                SESSION, "per_1", Action.COMMAND, ("ls /etc",), "call_1", ("ls *",)
            )
        ]

    def test_a_form_still_open_in_a_session_is_read_as_asked(self) -> None:
        """As opencode 2.4.1 lists them: pending forms only, each as it was
        opened."""
        form = {
            "id": "frm_1",
            "sessionID": SESSION,
            "title": "Questions",
            "metadata": {"kind": "question"},
            "fields": [
                {
                    "key": "q0",
                    "title": "Mood",
                    "description": "Which dusk should it be?",
                    "type": "string",
                    "options": [{"value": "Deep dusk", "label": "Deep dusk"}],
                    "custom": True,
                }
            ],
        }
        http = waiting_in([], [form])
        assert engine(http).waiting(SESSION) == [
            FormAsked(
                SESSION,
                "frm_1",
                (
                    FormField(
                        "q0",
                        "Mood",
                        "Which dusk should it be?",
                        (Choice("Deep dusk", "Deep dusk"),),
                        custom=True,
                    ),
                ),
            )
        ]


def test_active_sessions_are_read_from_the_engine_without_foreign_or_child_sessions():
    http = FakeHttpClient(
        replies={
            ("GET", f"{URL}/api/session/active"): {
                "data": {
                    session: {"type": "running"}
                    for session in (SESSION, "archived", "other", "child", "gone")
                }
            },
            ("GET", f"{URL}/api/session/{SESSION}"): {
                "data": {"metadata": {"osiris": "harness"}}
            },
            ("GET", f"{URL}/api/session/archived"): {
                "data": {"metadata": {"osiris": "harness", "archived": True}}
            },
            ("GET", f"{URL}/api/session/other"): {"data": {"metadata": {}}},
            ("GET", f"{URL}/api/session/child"): {
                "data": {"metadata": {"osiris": "harness"}, "parentID": SESSION}
            },
            ("GET", f"{URL}/api/session/gone"): HttpError(404, "gone"),
        }
    )
    assert engine(http).active_sessions() == frozenset({SESSION, "archived"})


def test_recovered_history_does_not_replay_already_projected_text():
    projected = {
        "data": [
            {"type": "user", "id": "q", "text": "question"},
            {
                "type": "assistant",
                "id": STEP,
                "content": [
                    {"type": "text", "text": "AB"},
                    {"type": "tool"},
                    {"type": "text", "text": ""},
                ],
            },
        ]
    }
    data = {"sessionID": SESSION, "assistantMessageID": STEP}
    http = FakeHttpClient(
        replies={
            (
                "GET",
                f"{URL}/api/session/{SESSION}/message?limit=200&order=asc",
            ): projected,
        },
        streams={
            f"{URL}/api/event": stream(
                {"type": "server.connected"},
                {
                    "type": "session.text.delta",
                    "data": {**data, "ordinal": 0, "delta": "B"},
                },
                {
                    "type": "session.text.ended",
                    "data": {**data, "ordinal": 0, "text": "AB"},
                },
                {
                    "type": "session.text.delta",
                    "data": {**data, "ordinal": 1, "delta": "C"},
                },
            ),
        },
    )
    adapter = engine(http)

    def recover():
        assert adapter.history(SESSION)[0].answer == "AB"

    assert list(adapter.events(recover)) == [Text(SESSION, "C")]


def test_active_ownership_read_retries_an_engine_error_other_than_deletion():
    http = FakeHttpClient(
        replies={
            ("GET", f"{URL}/api/session/active"): {
                "data": {SESSION: {"type": "running"}}
            },
            ("GET", f"{URL}/api/session/{SESSION}"): HttpError(500, "unavailable"),
        }
    )
    with pytest.raises(EngineError, match="HTTP 500"):
        engine(http).active_sessions()


@pytest.mark.parametrize(
    ("status", "error"),
    [(409, EngineBusy), (404, EngineNotFound), (500, EngineError)],
)
def test_an_http_error_from_opencode_comes_out_as_an_engine_error(
    status: int, error: type[EngineError]
) -> None:
    """The ACP Engine speaks no HTTP, so nothing above the adapter may need to."""
    path = f"{URL}/api/session/{SESSION}/interrupt"
    http = FakeHttpClient(replies={("POST", path): HttpError(status, "no")})
    with pytest.raises(error, match=f"HTTP {status}: no"):
        engine(http).stop(SESSION)


def test_an_event_stream_opencode_refuses_comes_out_as_an_engine_error() -> None:
    """The Engine port fails only with Engine errors, the stream too."""
    with pytest.raises(EngineNotFound, match="HTTP 404"):
        next(engine(FakeHttpClient()).events())
