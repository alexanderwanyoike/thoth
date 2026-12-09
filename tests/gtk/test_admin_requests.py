"""The Harness's side of an admin password request: a card in the Conversation
whose command asks, answered once, by the person or by lapsing (ADR 0018)."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import replace
from types import SimpleNamespace

import pytest
from gi.repository import GLib, Gtk
from osiris.platform.processes import FakeProcesses, Process

from thoth.bootstrap.admin_lifecycle import AdminLifecycle
from thoth.bootstrap.admin_object import AdminObject
from thoth.conversations import Conversation, LiveConversations
from thoth.engine import Finished
from thoth.glib_loop import MainLoopReports
from thoth.permissions import (
    EXPIRED,
    EXPIRED_REASON,
    AdminOutcome,
    AdminRequests,
    request_of,
)
from thoth.permissions.domain import HELPER_ARGV, NOT_THE_AGENTS, REFUSED
from thoth.ui.admin_cards import AdminCards
from thoth.way_in.admin_ingress import AdminIngress
from thoth.way_in.in_process_cards import InProcessCards

from .conftest import find, now, texts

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
    clock: Callable[[], float] = time.monotonic,
) -> SimpleNamespace:
    """The admin cards, over the Conversation on screen asking to install
    cowsay; ``brought_up`` and ``redrawn`` record what the window was asked."""
    talk = Conversation()
    talk.asked("install cowsay")
    harness, log = Harness(sudo_session), Log()
    requests = AdminRequests(processes, harness, log, uid=ME, clock=clock)
    state = SimpleNamespace(
        conversation=talk, admin_requests=requests, admin_log=log,
        brought_up=[], redrawn=[],
    )  # fmt: skip
    live = LiveConversations()
    live.keep("ses_1", talk)
    reports = MainLoopReports()
    reports.subscribe(live.apply)
    state.card_calls = InProcessCards(
        SimpleNamespace(), SimpleNamespace(), requests, lambda _: None, reports.deliver
    )
    reports.subscribe(state.card_calls.ended)
    state.admin_object = AdminObject(
        AdminIngress(requests, reports.deliver),
        lambda _invocation: Call(),
        lambda: engine,
        lambda session: live.get(session) is not None,
    )
    state.cards = AdminCards(
        SimpleNamespace(
            refresh=lambda: state.redrawn.append(True),
            service_reached=True,
            background=now,
        ),
        state.card_calls,
        clock=clock,
    )
    state.lifecycle = AdminLifecycle(
        SimpleNamespace(cards=state.card_calls, subscribe_changes=reports.subscribe),
        state.brought_up.append,
    )
    reports.subscribe(state.cards.changed)
    state.reports = reports
    return state


def test_the_agents_sudo_shows_a_card_in_its_conversation() -> None:
    state, call = app(), Call()
    state.admin_object.asked(300, COMMAND, call)
    request = state.conversation.turns[-1].admin
    assert request is not None and request.expires_at is not None
    assert replace(request, expires_at=None, request_id=None) == request_of(SUDO_LINE)
    assert (call.allowed, call.denied, call.refused) == ([], 0, [])
    assert (state.brought_up, state.redrawn) == (["ses_1"], [True])


def test_a_password_card_drawn_in_the_drawer_takes_the_keys() -> None:
    """Typed into the composer, the password would be sent to the model."""
    state, call = app(), Call()
    window = Gtk.Window()
    state.cards = AdminCards(
        SimpleNamespace(
            refresh=lambda: window.set_child(
                state.cards.card(state.conversation.turns[-1].admin, session="ses_1")
            ),
            service_reached=True,
            background=now,
        ),
        state.card_calls,
    )
    state.reports.subscribe(state.cards.changed)
    window.present()
    state.admin_object.asked(300, COMMAND, call)
    shown = state.cards.shown["ses_1"].card
    focus = window.get_focus()
    assert focus is not None and focus.is_ancestor(shown.entry)


def test_a_password_card_drawn_after_the_drawer_came_up_takes_the_keys() -> None:
    """The service opens the window on the card's Conversation: the drawer
    comes up first, with the keys in the composer, and the card is drawn
    when that Conversation loads."""
    state, call = app(), Call()
    window = Gtk.Window()
    composer = Gtk.Entry()
    window.set_child(composer)
    window.present()
    composer.grab_focus()
    state.admin_object.asked(300, COMMAND, call)
    card = state.cards.card(state.conversation.turns[-1].admin, session="ses_1")
    window.set_child(card)
    context = GLib.MainContext.default()
    while context.pending():
        context.iteration(False)
    focus = window.get_focus()
    assert focus is not None and focus.is_ancestor(card.entry)


def test_a_password_card_redrawn_does_not_take_the_keys_again() -> None:
    """The transcript redraws the card on every refresh. Taking the keys each
    time moved them out of the composer mid-sentence, and selected what the
    person had typed in the password field."""
    state, call = app(), Call()
    window = Gtk.Window()
    composer = Gtk.Entry()
    box = Gtk.Box()
    box.append(composer)
    window.set_child(box)
    window.present()
    state.admin_object.asked(300, COMMAND, call)
    card = state.cards.card(state.conversation.turns[-1].admin, session="ses_1")
    box.append(card)
    context = GLib.MainContext.default()
    while context.pending():
        context.iteration(False)
    composer.grab_focus()
    box.remove(card)
    box.append(card)
    while context.pending():
        context.iteration(False)
    assert composer.has_focus() or composer.get_focus_child() is not None


def test_a_password_card_first_drawn_greyed_out_takes_the_keys_once_usable() -> None:
    """Drawn before the service is reached, the card cannot take the keys;
    it must still take them once it can be answered."""
    state, call = app(), Call()
    host = SimpleNamespace(refresh=lambda: None, service_reached=False, background=now)
    state.cards = AdminCards(host, state.card_calls)
    window = Gtk.Window()
    composer = Gtk.Entry()
    box = Gtk.Box()
    box.append(composer)
    window.set_child(box)
    window.present()
    composer.grab_focus()
    state.admin_object.asked(300, COMMAND, call)
    request = state.conversation.turns[-1].admin
    card = state.cards.card(request, session="ses_1")
    box.append(card)
    context = GLib.MainContext.default()
    while context.pending():
        context.iteration(False)
    host.service_reached = True
    box.remove(card)
    box.append(state.cards.card(request, session="ses_1"))
    while context.pending():
        context.iteration(False)
    focus = window.get_focus()
    assert focus is not None and focus.is_ancestor(card.entry)


def test_allow_hands_the_password_to_the_helper_once_and_clears_the_card() -> None:
    state, call = app(), Call()
    state.admin_object.asked(300, COMMAND, call)
    card = state.cards.card(state.conversation.turns[-1].admin, session="ses_1")
    find(card, Gtk.PasswordEntry).set_text("hunter2")
    find(card, Gtk.Button, "Allow").emit("clicked")
    find(card, Gtk.Button, "Deny").emit("clicked")
    assert (call.allowed, call.denied) == (["hunter2"], 0)
    assert state.conversation.turns[-1].admin is None
    assert state.admin_log.answers == [("ses_1", tuple(COMMAND), True)]
    assert (state.cards.shown, state.admin_requests.answer("ses_1", None)) == (
        {},
        AdminOutcome.MISSING,
    )


def test_deny_refuses_the_helper() -> None:
    state, call = app(), Call()
    state.admin_object.asked(300, COMMAND, call)
    card = state.cards.card(state.conversation.turns[-1].admin, session="ses_1")
    find(card, Gtk.Button, "Deny").emit("clicked")
    assert (call.allowed, call.denied) == ([], 1)
    assert state.admin_log.answers == [("ses_1", tuple(COMMAND), False)]


def test_a_card_that_lapses_refuses_and_goes_away() -> None:
    state, call = app(), Call()
    state.admin_object.asked(300, COMMAND, call)
    state.card_calls.answer_admin(
        "ses_1", None, state.conversation.turns[-1].admin.request_id
    )
    assert (call.allowed, call.denied) == ([], 1)
    assert state.conversation.turns[-1].admin is None


def test_attack_a_caller_that_is_not_the_helper_is_refused_with_no_card() -> None:
    state, call = app(), Call()
    state.admin_object.asked(400, COMMAND, call)
    assert call.refused == [REFUSED]
    assert state.conversation.turns[-1].admin is None


def test_a_sudo_that_is_not_the_agents_is_left_to_the_helper() -> None:
    state, call = app(engine=999), Call()
    state.admin_object.asked(300, COMMAND, call)
    assert call.refused == [NOT_THE_AGENTS]
    assert state.conversation.turns[-1].admin is None


def test_a_second_request_while_one_waits_is_refused() -> None:
    state, first, second = app(), Call(), Call()
    state.admin_object.asked(300, COMMAND, first)
    state.admin_object.asked(300, COMMAND, second)
    assert (second.allowed, second.denied) == ([], 1)
    assert (first.allowed, first.denied) == ([], 0)


def test_an_answer_that_ends_after_its_sudo_is_gone_lets_its_card_lapse() -> None:
    processes = FakeProcesses(dict(PROCESSES.table))
    state, call = app(processes=processes), Call()
    state.admin_object.asked(300, COMMAND, call)
    del processes.table[300], processes.table[200]
    state.card_calls.ended(Finished("ses_1"))

    assert (call.allowed, call.denied) == ([], 1)
    assert state.conversation.turns[-1].admin is None


def test_a_card_stays_after_its_answer_ends_while_its_sudo_waits() -> None:
    """opencode moves a slow command to the background and ends the answer;
    the sudo keeps running and waits on the helper for the password."""
    state, call = app(), Call()
    state.admin_object.asked(300, COMMAND, call)
    state.card_calls.ended(Finished("ses_1"))

    assert (call.allowed, call.denied) == ([], 0)
    assert state.conversation.turns[-1].admin is not None


def test_a_card_closes_on_the_next_tick_once_its_sudo_has_gone() -> None:
    """Stop, or a killed background command, ends the sudo with no answer
    ending after it; a card left behind would refuse the next sudo."""
    processes = FakeProcesses(dict(PROCESSES.table))
    state, call = app(processes=processes), Call()
    state.admin_object.asked(300, COMMAND, call)
    del processes.table[300], processes.table[200]

    assert state.card_calls.expire_admin("ses_1")
    assert state.conversation.turns[-1].admin is None
    assert state.conversation.turns[-1].note != EXPIRED_REASON
    again = Call()
    processes.table.update(PROCESSES.table)
    state.admin_object.asked(300, COMMAND, again)
    assert state.conversation.turns[-1].admin is not None


def test_a_card_kept_past_its_answer_still_expires() -> None:
    now = [100.0]
    state, call = app(clock=lambda: now[0]), Call()
    state.admin_object.asked(300, COMMAND, call)
    state.card_calls.ended(Finished("ses_1"))
    now[0] = 390.0

    assert state.card_calls.expire_admin("ses_1")
    assert (call.allowed, call.denied, call.refused) == ([], 0, [EXPIRED])
    assert state.conversation.turns[-1].admin is None


def test_attack_a_debugger_attached_while_the_card_waits_gets_no_password() -> None:
    """Checked again when the person allows: the helper waits for minutes, and
    the agent's shell, its ancestor, may attach to it meanwhile."""
    processes = FakeProcesses(dict(PROCESSES.table))
    state, call = app(processes=processes), Call()
    state.admin_object.asked(300, COMMAND, call)
    helper = processes.table[300]
    processes.table[300] = Process(
        helper.pid, helper.parent, helper.name, helper.uid, helper.euid,
        helper.cmdline, helper.exe, tracer=100,
    )  # fmt: skip
    card = state.cards.card(state.conversation.turns[-1].admin, session="ses_1")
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
    made: list[Call] = []
    asked: list[tuple[int, list[str], object]] = []

    def wrapped(_invocation: object) -> Call:
        made.append(Call())
        return made[-1]

    state = app()
    cards = AdminObject(
        AdminIngress(state.admin_requests, lambda _: None),
        wrapped,
        lambda: 50,
        lambda _session: False,
    )
    cards.asked = lambda caller, command, given: asked.append((caller, command, given))
    parameters = GLib.Variant("(ass)", (COMMAND, "[sudo] password: "))
    cards.method_call(
        Bus(pid), ":1.42", "/", "iface", "AskPassword", parameters, object()
    )
    return made, asked


def test_attack_a_caller_the_bus_cannot_name_is_refused_through_the_call() -> None:
    made, asked = called(None)

    assert ([call.refused for call in made], asked) == ([[REFUSED]], [])


def test_the_caller_the_bus_names_is_judged_with_the_same_call() -> None:
    made, asked = called(300)

    assert asked == [(300, COMMAND, made[0])]
    assert len(made) == 1


def test_a_card_left_unanswered_lapses_by_itself(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The helper gives up after a while; the card goes before it does."""
    timers: list[object] = []
    real = GLib.timeout_add_seconds

    def timeout_add_seconds(_seconds: int, lapsed: object) -> int:
        timers.append(lapsed)
        # A real source, as answering removes it; it never fires here.
        return real(3600, lambda: False)

    monkeypatch.setattr(
        "thoth.ui.admin_cards.GLib.timeout_add_seconds", timeout_add_seconds
    )
    now = [100.0]
    state, call = app(clock=lambda: now[0]), Call()
    state.admin_object.asked(300, COMMAND, call)
    card = state.cards.card(state.conversation.turns[-1].admin, session="ses_1")
    service_tick, display_tick = timers
    assert callable(service_tick)
    assert callable(display_tick)
    assert "Expires in 5 min" in texts(card)
    now[0] += 60
    assert display_tick() is True
    assert "Expires in 4 min" in texts(card)
    now[0] = 390.0
    assert display_tick() is False
    assert not card.get_sensitive()
    assert not service_tick()
    assert (call.allowed, call.denied, call.refused) == ([], 0, [EXPIRED])
    assert state.conversation.turns[-1].admin is None
    assert state.conversation.turns[-1].note == EXPIRED_REASON


def test_a_request_no_card_shows_draws_an_empty_card() -> None:
    card = app().cards.card(request_of(SUDO_LINE))
    assert isinstance(card, Gtk.Box)
    assert card.get_first_child() is None


def test_answering_at_the_deadline_shows_the_expiry_reason() -> None:
    now = [100.0]
    state, call = app(clock=lambda: now[0]), Call()
    state.admin_object.asked(300, COMMAND, call)
    now[0] = 390.0

    state.card_calls.answer_admin(
        "ses_1", "late", state.conversation.turns[-1].admin.request_id
    )

    assert call.allowed == [] and call.refused == [EXPIRED]
    assert state.conversation.turns[-1].admin is None
    assert state.conversation.turns[-1].note == EXPIRED_REASON
