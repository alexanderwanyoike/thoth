"""The Harness's side of an admin password request: a card in the Conversation
whose command asks, answered once, by the person or by lapsing (ADR 0018)."""

from __future__ import annotations

from types import SimpleNamespace

from gi.repository import GLib, Gtk
from osiris.platform.processes import FakeProcesses, Process

from thoth.conversations import Conversation
from thoth.permissions import AdminRequests, request_of
from thoth.permissions.domain import HELPER_ARGV, NOT_THE_AGENTS, REFUSED
from thoth.ui import app as main

from .conftest import find

ME = 1000
SUDO_LINE = ("/usr/bin/sudo", "-k", "-A", "pacman", "-S", "cowsay")
COMMAND = ["pacman", "-S", "cowsay"]


def process(
    pid: int,
    parent: int,
    name: str,
    *cmdline: str,
    euid: int = ME,
    exe: str | None = None,
) -> Process:
    return Process(pid, parent, name, ME, euid, tuple(cmdline), exe)


PROCESSES = FakeProcesses({
    50: process(50, 1, "opencode", "/usr/bin/opencode", "serve", "--service",
                exe="/usr/bin/opencode"),
    100: process(100, 50, "bash", "/usr/bin/bash", "-c", "sudo pacman -S cowsay",
                 exe="/usr/bin/bash"),
    200: process(200, 100, "sudo", *SUDO_LINE, euid=0),
    300: process(300, 200, "askpass", *HELPER_ARGV, "[sudo] password: ",
                 exe="/usr/bin/python3.14"),
    400: process(400, 100, "steal", "/home/tester/steal", exe="/home/tester/steal"),
})  # fmt: skip


class Call:
    """The helper's waiting call, as the use case answers it."""

    def __init__(self) -> None:
        self.allowed: list[str] = []
        self.denied = 0
        self.refused: list[str] = []

    def allow(self, password: str) -> None:
        self.allowed.append(password)

    def deny(self) -> None:
        self.denied += 1

    def refuse(self, error: str, _reason: str) -> None:
        self.refused.append(error)


class Harness:
    def __init__(self, sudo_session: str | None) -> None:
        self.sudo_session = sudo_session

    def running_sudo(self) -> str | None:
        return self.sudo_session


class Log:
    def __init__(self) -> None:
        self.answers: list[tuple[str, tuple[str, ...], bool]] = []

    def write(self, kind: str, **fields: object) -> None:
        assert kind == "admin"
        command = fields["command"]
        assert isinstance(command, list)
        self.answers.append(
            (str(fields["session"]), tuple(command), bool(fields["approved"]))
        )


def app(
    sudo_session: str | None = "ses_1",
    engine: int | None = 50,
    processes: FakeProcesses = PROCESSES,
) -> SimpleNamespace:
    talk = Conversation()
    talk.asked("install cowsay")
    harness, log = Harness(sudo_session), Log()
    state = SimpleNamespace(
        uid=ME, engine_pid=engine, harness=harness, session="ses_1",
        conversation=talk, backgrounded={}, admin_cards={}, open=True,
        log=object(), home=None,
        admin_requests=AdminRequests(processes, harness, log, uid=ME),
        admin_log=log,
        drawer=SimpleNamespace(refresh=lambda **_kw: None, summon=lambda: None),
    )  # fmt: skip
    for name in ("_conversation_of", "admin_answer", "admin_card", "_show_admin_card"):
        method = getattr(main.Application, name)
        setattr(state, name, lambda *args, _m=method, **kw: _m(state, *args, **kw))
    state.load_history = lambda: None
    state.programs = lambda: None
    state.background = lambda _work, _done: None
    return state


def test_the_agents_sudo_shows_a_card_in_its_conversation() -> None:
    state, call = app(), Call()
    main.Application.admin_asked(state, 300, COMMAND, call)
    assert state.conversation.turns[-1].admin == request_of(SUDO_LINE)
    assert (call.allowed, call.denied, call.refused) == ([], 0, [])


def test_allow_hands_the_password_to_the_helper_once_and_clears_the_card() -> None:
    state, call = app(), Call()
    main.Application.admin_asked(state, 300, COMMAND, call)
    card = state.admin_card(state.conversation.turns[-1].admin)
    find(card, Gtk.PasswordEntry).set_text("hunter2")
    find(card, Gtk.Button, "Allow").emit("clicked")
    find(card, Gtk.Button, "Deny").emit("clicked")
    assert (call.allowed, call.denied) == (["hunter2"], 0)
    assert state.conversation.turns[-1].admin is None
    assert state.admin_log.answers == [("ses_1", tuple(COMMAND), True)]
    assert (state.admin_cards, state.admin_requests.answer("ses_1", None)) == (
        {},
        False,
    )


def test_deny_refuses_the_helper() -> None:
    state, call = app(), Call()
    main.Application.admin_asked(state, 300, COMMAND, call)
    card = state.admin_card(state.conversation.turns[-1].admin)
    find(card, Gtk.Button, "Deny").emit("clicked")
    assert (call.allowed, call.denied) == ([], 1)
    assert state.admin_log.answers == [("ses_1", tuple(COMMAND), False)]


def test_a_card_that_lapses_refuses_and_goes_away() -> None:
    state, call = app(), Call()
    main.Application.admin_asked(state, 300, COMMAND, call)
    main.Application.admin_answer(state, "ses_1", None)
    assert (call.allowed, call.denied) == ([], 1)
    assert state.conversation.turns[-1].admin is None


def test_attack_a_caller_that_is_not_the_helper_is_refused_with_no_card() -> None:
    state, call = app(), Call()
    main.Application.admin_asked(state, 400, COMMAND, call)
    assert call.refused == [REFUSED]
    assert state.conversation.turns[-1].admin is None


def test_a_sudo_that_is_not_the_agents_is_left_to_the_helper() -> None:
    state, call = app(engine=999), Call()
    main.Application.admin_asked(state, 300, COMMAND, call)
    assert call.refused == [NOT_THE_AGENTS]
    assert state.conversation.turns[-1].admin is None


def test_a_second_request_while_one_waits_is_refused() -> None:
    state, first, second = app(), Call(), Call()
    main.Application.admin_asked(state, 300, COMMAND, first)
    main.Application.admin_asked(state, 300, COMMAND, second)
    assert (second.allowed, second.denied) == ([], 1)
    assert (first.allowed, first.denied) == ([], 0)


def test_an_answer_that_ends_lets_its_card_lapse() -> None:
    state, call = app(), Call()
    main.Application.admin_asked(state, 300, COMMAND, call)
    main.Application._ended(state, "ses_1", Conversation())
    assert (call.allowed, call.denied) == ([], 1)


def test_attack_a_debugger_attached_while_the_card_waits_gets_no_password() -> None:
    """Checked again when the person allows: the helper waits for minutes, and
    the agent's shell, its ancestor, may attach to it meanwhile."""
    processes = FakeProcesses(dict(PROCESSES.table))
    state, call = app(processes=processes), Call()
    main.Application.admin_asked(state, 300, COMMAND, call)
    helper = processes.table[300]
    processes.table[300] = Process(
        helper.pid, helper.parent, helper.name, helper.uid, helper.euid,
        helper.cmdline, helper.exe, tracer=100,
    )  # fmt: skip
    card = state.admin_card(state.conversation.turns[-1].admin)
    find(card, Gtk.PasswordEntry).set_text("hunter2")
    find(card, Gtk.Button, "Allow").emit("clicked")
    assert (call.allowed, call.denied) == ([], 1)


class Bus:
    """The session bus, saying which process ``pid`` sent the call, or failing
    to when it is None."""

    def __init__(self, pid: int | None) -> None:
        self.pid = pid

    def call(self, *args: object) -> None:
        identified = args[-1]
        assert callable(identified)
        identified(self, "result")

    def call_finish(self, _result: object) -> GLib.Variant:
        if self.pid is None:
            raise GLib.Error("the sender has gone")
        return GLib.Variant("(u)", (self.pid,))


def called(pid: int | None) -> tuple[list[Call], list[tuple[int, list[str], object]]]:
    """The helper's D-Bus call, through the window's handler; each call the
    window wraps is one more in the list."""
    state, made = app(), []
    asked: list[tuple[int, list[str], object]] = []

    def wrapped(_invocation: object) -> Call:
        made.append(Call())
        return made[-1]

    state.admin_call_of = wrapped
    state.admin_asked = lambda caller, command, given: asked.append(
        (caller, command, given)
    )
    parameters = GLib.Variant("(ass)", (COMMAND, "[sudo] password: "))
    main.Application._admin_call(
        state, Bus(pid), ":1.42", "/", "iface", "AskPassword", parameters, object()
    )
    return made, asked


def test_attack_a_caller_the_bus_cannot_name_is_refused_through_the_call() -> None:
    made, asked = called(None)

    assert ([call.refused for call in made], asked) == ([[REFUSED]], [])


def test_the_caller_the_bus_names_is_judged_with_the_same_call() -> None:
    made, asked = called(300)

    assert asked == [(300, COMMAND, made[0])]
    assert len(made) == 1
