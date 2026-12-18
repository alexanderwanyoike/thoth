"""A turn in the drawer: its answer and what it changed."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime

from gi.repository import GLib, Gtk

from thoth.activity import Step
from thoth.conversations import State, Turn
from thoth.detail import FOLD
from thoth.engine import Action, ActionFields, FormAsked, FormField, Progress, Task
from thoth.log import Change
from thoth.markdown import InlineStyle
from thoth.permissions import AdminRequest, Asking
from thoth.ui.embed_source import EmbedSource
from thoth.ui.go_back_choices import GoBackChoices
from thoth.ui.turn_cards import TurnCards
from thoth.ui.turn_view import TurnView

from .conftest import PNG_1X1, find, shown, texts, widgets

STYLE = InlineStyle(code_foreground="#ffffff", code_background="#000000")
MADE = Change("Made Harbour", {"action": "delete_theme", "name": "harbour"})
APPLIED = Change("Applied Harbour", {"action": "apply_theme", "name": "nord"})


def drawn(
    turn: Turn,
    cards: list[str] | None = None,
    clock: Callable[[], float] = lambda: 0.0,
) -> TurnView:
    def card(name: str) -> Gtk.Widget:
        (cards if cards is not None else []).append(name)
        return Gtk.Label(label=f"card for {name}")

    view = TurnView(turn, TurnCards(program=card), clock=clock)
    view.update(turn, STYLE, None)
    return view


def finished(*changes: Change) -> Turn:
    return Turn("make it calm", "Done.", State.DONE, changes=list(changes))


def test_short_paragraphs_leave_a_small_visible_gap() -> None:
    def height(answer: str) -> int:
        view = drawn(Turn("What next?", answer, State.DONE))
        return view.answer.measure(Gtk.Orientation.VERTICAL, 320)[1]

    gap = height("One.\n\nTwo.") - height("One.") - height("Two.")
    assert 0 < gap <= 8


def test_a_turn_that_changed_something_says_what_with_no_undo() -> None:
    view = drawn(finished(MADE, APPLIED))
    assert "Made Harbour  ·  Applied Harbour" in texts(view)
    assert not any(
        isinstance(w, Gtk.Button) and w.get_label() == "Undo" for w in widgets(view)
    )


def test_a_turn_that_changed_nothing_shows_no_changes() -> None:
    view = drawn(finished())
    assert not any(w.has_css_class("harness-chip") for w in widgets(view))


def test_a_turn_that_changed_programs_shows_a_card_for_each() -> None:
    cards: list[str] = []
    turn = finished(
        Change("Made Pomodoro", None, program="pomodoro"),
        Change("Made Notes", None, program="notes"),
    )
    view = drawn(turn, cards=cards)
    assert cards == ["pomodoro", "notes"]
    assert "card for pomodoro" in texts(view)


def test_a_working_turn_says_it_is_thinking_and_for_how_long() -> None:
    now = [100.0]
    turn = Turn("make a timer")
    view = drawn(turn, clock=lambda: now[0])
    now[0] = 114.0
    view.update(turn, STYLE, None)
    assert "Thinking" in shown(view)
    assert "14s" in shown(view)


def happens(condition: Callable[[], bool], within: float = 2.0) -> bool:
    """Whether condition comes true while the main loop runs, within seconds."""
    deadline = time.monotonic() + within
    while time.monotonic() < deadline:
        GLib.MainContext.default().iteration(False)
        if condition():
            return True
        time.sleep(0.01)
    return False


def test_the_time_counts_up_each_second_while_osiris_works() -> None:
    now = [100.0]
    view = drawn(Turn("make a timer"), clock=lambda: now[0])
    now[0] = 103.0
    assert happens(lambda: "3s" in shown(view))


def test_closing_a_conversation_still_answering_stops_its_counting() -> None:
    """Review of #213: the timer kept the row, and ticked on unseen."""
    from .test_drawer import drawer

    window, _ = drawer()
    window.app.conversation.asked("make it calm")
    window.refresh()
    working = window.transcript.views[0].working
    assert working.ticking

    window.clear()

    assert not working.ticking


def test_once_the_answer_ends_the_working_row_goes_and_stops_counting() -> None:
    turn = Turn("make a timer")
    view = drawn(turn)
    turn.end(State.DONE)
    view.update(turn, STYLE, None)
    assert "Thinking" not in shown(view)
    assert not view.working.ticking


def test_what_osiris_did_is_kept_folded_under_the_answer() -> None:
    turn = finished()
    turn.steps = [
        Step("edit", ("pomodoro/main.py",)),
        Step(Action.COMMAND, ("ls /etc",), allowed=False),
    ]
    record = find(drawn(turn), Gtk.Expander)
    assert record.get_label() == "Used 2 tools"
    assert not record.get_expanded()
    steps = record.get_child()
    assert steps.get_first_child() is None
    record.set_expanded(True)
    assert "Edited pomodoro/main.py" in texts(steps)
    assert "Not allowed to run ls /etc" in texts(steps)
    icons = [w.get_icon_name() for w in widgets(steps) if isinstance(w, Gtk.Image)]
    assert icons == ["object-select-symbolic", "changes-prevent-symbolic"]


def _opened_step(view: TurnView) -> Gtk.Expander:
    record = find(view, Gtk.Expander)
    record.set_expanded(True)
    step = find(record.get_child(), Gtk.Expander)
    step.set_expanded(True)
    return step


def test_a_step_opens_to_show_what_it_asked_and_what_came_back() -> None:
    turn = finished()
    turn.steps = [
        Step(
            Action.COMMAND,
            ("ls /etc",),
            fields=ActionFields(command="ls /etc | head -2"),
            output="NetworkManager\nUPower\n",
        )
    ]
    record = find(drawn(turn), Gtk.Expander)
    record.set_expanded(True)
    step = find(record.get_child(), Gtk.Expander)
    assert texts(step.get_label_widget()) == ["Ran ls /etc"]
    assert not step.get_expanded()
    assert step.get_child() is None
    step.set_expanded(True)
    assert {"ls /etc | head -2", "NetworkManager", "UPower"} <= set(
        texts(step.get_child())
    )


def test_a_step_shows_its_output_once_it_arrives() -> None:
    turn = Turn("list /etc", "", State.ANSWERING)
    running = Step(Action.COMMAND, ("ls /etc",), fields=ActionFields(command="ls /etc"))
    turn.steps = [running]
    view = drawn(turn)
    step = _opened_step(view)
    turn.steps = [replace(running, output="NetworkManager\n")]
    view.update(turn, STYLE, None)
    assert "NetworkManager" in texts(step.get_child())


def test_a_collapsed_step_rebuilds_its_detail_when_reopened_after_output_arrives() -> (
    None
):
    turn = Turn("list /etc", "", State.ANSWERING)
    running = Step(Action.COMMAND, ("ls /etc",), fields=ActionFields(command="ls /etc"))
    turn.steps = [running]
    view = drawn(turn)
    step = _opened_step(view)
    step.set_expanded(False)
    turn.steps = [replace(running, output="NetworkManager\n")]
    view.update(turn, STYLE, None)
    assert step.get_child() is None
    step.set_expanded(True)
    assert "NetworkManager" in texts(step.get_child())


def test_an_edit_step_marks_the_lines_it_removed_and_added() -> None:
    turn = finished()
    turn.steps = [
        Step(
            "edit",
            ("main.py",),
            fields=ActionFields(path="main.py", old_text="a = 1", new_text="a = 2"),
        )
    ]
    step = _opened_step(drawn(turn))
    marked = {
        w.get_text(): w.get_css_classes()
        for w in widgets(step.get_child())
        if isinstance(w, Gtk.Label)
    }
    assert "harness-removed" in marked["- a = 1"]
    assert "harness-added" in marked["+ a = 2"]


def test_long_output_is_folded_until_asked_for() -> None:
    turn = finished()
    output = "".join(f"line {n}\n" for n in range(40))
    turn.steps = [
        Step(Action.COMMAND, ("seq",), input={"command": "seq"}, output=output)
    ]
    step = _opened_step(drawn(turn))
    assert "line 39" not in texts(step.get_child())
    more = find(step.get_child(), Gtk.Button)
    assert more.get_label() == f"Show {40 - FOLD} more lines"
    more.emit("clicked")
    assert "line 39" in texts(step.get_child())


def test_a_refused_step_shows_the_rule_that_refused_it() -> None:
    turn = finished()
    turn.steps = [
        Step(Action.COMMAND, ("ls",), allowed=False, refused_by="Runs only with X on")
    ]
    step = _opened_step(drawn(turn))
    note = next(
        w
        for w in widgets(step.get_child())
        if isinstance(w, Gtk.Label) and w.get_text() == "Runs only with X on"
    )
    assert "harness-step-note" in note.get_css_classes()


def test_a_tool_shows_its_inputs() -> None:
    turn = finished()
    turn.steps = [Step("osiris_apply_theme", ("*",), input={"name": "calm-night"})]
    step = _opened_step(drawn(turn))
    assert "name: calm-night" in texts(step.get_child())


def test_an_action_held_for_the_person_shows_its_card_under_the_answer() -> None:
    turn = Turn("list /etc", "Looking.", State.ANSWERING)
    turn.asking = Asking("ses_1", "per_1", Action.COMMAND, ("ls /etc",))
    turn.held = Step(Action.COMMAND, ("ls /etc",))
    asked: list[Turn] = []

    def approval_card(held: Turn) -> Gtk.Widget:
        asked.append(held)
        return Gtk.Label(label="approval card")

    view = TurnView(
        turn, TurnCards(program=lambda _n: Gtk.Box(), approval=approval_card)
    )
    view.update(turn, STYLE, None)
    assert asked == [turn]
    assert "approval card" in texts(view)


def test_what_the_model_asks_shows_its_card_under_the_answer() -> None:
    turn = Turn("make it lavender", "One thing first.", State.ANSWERING)
    turn.form = FormAsked("ses_1", "frm_1", (FormField("q0", "Mood", "Which?"),))
    asked: list[Turn] = []

    def form_card(waiting: Turn) -> Gtk.Widget:
        asked.append(waiting)
        return Gtk.Label(label="form card")

    view = TurnView(turn, TurnCards(program=lambda _n: Gtk.Box(), form=form_card))
    view.update(turn, STYLE, None)
    assert asked == [turn]
    assert "form card" in texts(view)


def test_an_answer_that_took_no_steps_keeps_no_record() -> None:
    view = drawn(finished())
    assert not any(text.startswith("Used") for text in shown(view))


def test_a_command_waiting_for_the_password_shows_its_card_under_the_answer() -> None:
    asked: list[AdminRequest] = []
    card = Gtk.Label(label="admin card")

    def admin_card(request: AdminRequest) -> Gtk.Widget:
        asked.append(request)
        return card

    turn = Turn("install cowsay", "Installing.", State.ANSWERING)
    turn.admin = AdminRequest(("pacman", "-S", "cowsay"))
    view = TurnView(turn, TurnCards(program=Gtk.Label, admin=admin_card))
    view.update(turn, STYLE, None)
    view.update(turn, STYLE, None)
    assert asked[-1] == turn.admin
    assert card.get_parent() is view.extras
    turn.admin = None
    view.update(turn, STYLE, None)
    assert "admin card" not in texts(view)


def test_the_engines_task_list_shows_each_step_and_how_far_it_has_got() -> None:
    tasks = [
        Task("Create c.txt", Progress.DONE),
        Task("Edit a.txt", Progress.UNDER_WAY),
        Task("Run the tests", Progress.TO_DO),
    ]
    view = drawn(Turn("make two files", "", State.ANSWERING, tasks=tasks))
    rows = [w for w in widgets(view) if w.has_css_class("harness-task")]
    assert [texts(row) for row in rows] == [
        ["Create c.txt"],
        ["Edit a.txt"],
        ["Run the tests"],
    ]
    assert [
        next(c for c in ("done", "under-way", "to-do") if row.has_css_class(c))
        for row in rows
    ] == ["done", "under-way", "to-do"]


def test_the_task_list_stays_once_the_answer_ends() -> None:
    turn = Turn(
        "make two files",
        "Done.",
        State.DONE,
        tasks=[Task("Create c.txt", Progress.DONE)],
    )
    assert "Create c.txt" in texts(drawn(turn))


def test_a_note_about_the_question_is_shown_under_its_answer() -> None:
    """Such as why it could not be gone back to."""
    turn = Turn("make x.txt", "Made it.", State.DONE, note="Nothing went back.")
    assert "Nothing went back." in texts(drawn(turn))


def edited(state: State) -> Turn:
    turn = Turn("tidy main.py", "Tidied.", state, message="msg_3")
    turn.steps.append(Step("edit", ("main.py",)))
    turn.changes.append(
        Change(
            "pomodoro: Tidy",
            {"action": "revert_commit", "name": "pomodoro", "commit": "abc"},
            "pomodoro",
        )
    )
    return turn


def icon_button(root: Gtk.Widget, icon: str) -> Gtk.Button:
    return next(
        w
        for w in widgets(root)
        if isinstance(w, Gtk.Button) and w.get_icon_name() == icon
    )


def going_back(may: bool, state: State = State.DONE) -> tuple[TurnView, Turn, list]:
    asked: list[tuple[str, Turn]] = []
    turn = Turn("make y.txt", "Made it.", state, message="msg_2")
    view = TurnView(
        turn,
        TurnCards(program=lambda _n: Gtk.Label()),
        GoBackChoices(
            edit=lambda t: asked.append(("edit", t)),
            try_again=lambda t: asked.append(("again", t)),
            may_go_back=lambda _t: may,
        ),
    )
    view.update(turn, STYLE, None)
    return view, turn, asked


def test_a_question_is_edited_from_a_pencil_beside_it() -> None:
    view, turn, asked = going_back(may=True)
    pencil = icon_button(view, "document-edit-symbolic")
    question = next(
        w for w in widgets(view) if "harness-question" in w.get_css_classes()
    )
    assert pencil.get_parent() is question.get_parent()
    assert pencil.get_visible()
    assert pencil.get_tooltip_text().startswith("Edit this question")
    pencil.emit("clicked")
    assert asked == [("edit", turn)]


def test_the_pencil_is_hidden_while_the_question_may_not_be_gone_back_to() -> None:
    view, _, _ = going_back(may=False, state=State.ANSWERING)
    assert not icon_button(view, "document-edit-symbolic").get_visible()


def tried(may: bool) -> tuple[TurnView, Turn, list[Turn]]:
    again: list[Turn] = []
    turn = Turn("make y.txt", "Made it.", State.DONE, message="msg_2")
    view = TurnView(
        turn,
        TurnCards(program=lambda _n: Gtk.Label()),
        GoBackChoices(try_again=again.append, may_try_again=lambda _t: may),
    )
    view.update(turn, STYLE, None)
    return view, turn, again


def test_the_latest_answer_is_tried_again_from_an_arrow_by_its_model_and_time() -> None:
    view, turn, again = tried(may=True)
    arrow = icon_button(view, "view-refresh-symbolic")
    line = arrow.get_parent()
    assert any(
        "harness-meta" in w.get_css_classes() and "make" not in w.get_text()
        for w in widgets(line)
        if isinstance(w, Gtk.Label)
    )
    assert arrow.get_tooltip_text().startswith("Try this question again")
    arrow.emit("clicked")
    assert again == [turn]


def test_an_answer_that_may_not_be_tried_again_has_no_arrow() -> None:
    view, _, _ = tried(may=False)
    assert not any(
        isinstance(w, Gtk.Button) and w.get_icon_name() == "view-refresh-symbolic"
        for w in widgets(view)
    )


def test_a_reopened_answer_shows_when_it_finished_not_when_it_was_opened() -> None:
    finished = datetime(2026, 11, 21, 3, 7).timestamp()
    view = drawn(Turn("make a theme", "Done.", State.DONE, finished=finished))
    assert any(
        isinstance(w, Gtk.Label) and "03:07" in w.get_text() for w in widgets(view)
    )


def test_an_answer_draws_the_time_its_turn_holds_now() -> None:
    turn = Turn(
        "make a theme",
        "Done.",
        State.DONE,
        finished=datetime(2026, 11, 21, 3, 7).timestamp(),
    )
    view = drawn(turn)
    turn.finished = datetime(2026, 11, 21, 4, 9).timestamp()
    view.update(turn, STYLE, None)
    assert any(
        isinstance(w, Gtk.Label) and "04:09" in w.get_text() for w in widgets(view)
    )


def test_an_answer_has_no_row_of_text_buttons_for_going_back_or_changes() -> None:
    """Only quiet icons: the words made every answer look busy."""
    turn = edited(State.DONE)
    view = TurnView(
        turn,
        TurnCards(program=lambda _n: Gtk.Label()),
        GoBackChoices(
            edit=lambda _t: None,
            try_again=lambda _t: None,
            may_go_back=lambda _t: True,
            may_try_again=lambda _t: True,
        ),
    )
    view.update(turn, STYLE, None)
    labels = {w.get_label() for w in widgets(view) if isinstance(w, Gtk.Button)}
    assert not labels & {"Edit", "Try again", "Changes"}


def test_a_skill_proposed_while_answering_has_its_card_under_the_answer() -> None:
    from thoth.proposals import Proposal

    tidy = Proposal("tidy-imports", "Sort imports", "Run ruff.")
    turn = Turn("tidy my imports", "Done.", State.DONE, proposals=[tidy])
    view = TurnView(
        turn,
        TurnCards(
            program=lambda name: Gtk.Label(label=name),
            proposal=lambda p: Gtk.Label(label=f"card for {p.name}"),
        ),
    )
    view.update(turn, STYLE, None)
    assert "card for tidy-imports" in texts(view)


def test_an_opened_step_with_a_long_unbroken_line_never_widens_the_answer() -> None:
    """Like the approval card, a step's detail wraps a long line inside
    itself (#226)."""
    from thoth.ui.activity_record import ActivityRecord

    unbroken = (
        "tools.osiris.create_theme({label:'Midnight',seed:'#ffaa00',"
        "harmony:'analogous',mood:'calm'})"
    )

    def narrowest(step: Step) -> int:
        record = ActivityRecord()
        record.show_steps([step])
        # A collapsed expander holds its child outside the widget tree.
        record.set_expanded(True)
        for expander in widgets(record):
            if isinstance(expander, Gtk.Expander):
                expander.set_expanded(True)
        return record.measure(Gtk.Orientation.HORIZONTAL, -1)[0]

    tool = Step("osiris_create_theme", ("x",), call="c", input={"code": "x"})
    command = Step(Action.COMMAND, ("ls",), call="c", input={"command": "ls"})
    assert narrowest(replace(tool, input={"code": unbroken})) == narrowest(tool)
    assert narrowest(
        replace(command, input={"command": unbroken}, resources=(unbroken,))
    ) == narrowest(command)


def test_an_answers_picture_is_found_in_the_conversations_folder(tmp_path) -> None:
    (tmp_path / "shot.png").write_bytes(PNG_1X1)
    turn = Turn("show me", "Here:\n\n![the shot](shot.png)", State.DONE)

    view = TurnView(
        turn, TurnCards(program=Gtk.Label), embeds=EmbedSource(lambda: tmp_path)
    )
    view.update(turn, STYLE, None)

    assert [w for w in widgets(view) if isinstance(w, Gtk.Picture)]
    assert not [t for t in texts(view) if t.startswith("Picture not found")]


def test_a_picture_is_not_drawn_again_while_the_answer_around_it_grows(
    tmp_path,
) -> None:
    """Decoding a picture or preparing a video again on every word the model
    writes would stall the window."""
    (tmp_path / "shot.png").write_bytes(PNG_1X1)
    turn = Turn("show me", "- one ![the shot](shot.png)", State.ANSWERING)
    view = TurnView(
        turn, TurnCards(program=Gtk.Label), embeds=EmbedSource(lambda: tmp_path)
    )
    view.update(turn, STYLE, None)
    (before,) = [w for w in widgets(view) if isinstance(w, Gtk.Picture)]

    turn.answer += "\n- two"
    view.update(turn, STYLE, None)

    (after,) = [w for w in widgets(view) if isinstance(w, Gtk.Picture)]
    assert after is before


def test_an_answers_web_picture_is_asked_of_the_service(tmp_path) -> None:
    (tmp_path / "kept").write_bytes(PNG_1X1)
    turn = Turn("show me", "![the shot](https://example.test/s.png)", State.DONE)
    asked: list[str] = []

    def fetch(address, done) -> None:
        asked.append(address)
        done(tmp_path / "kept")

    view = TurnView(turn, TurnCards(program=Gtk.Label), embeds=EmbedSource(fetch=fetch))
    view.update(turn, STYLE, None)

    assert asked == ["https://example.test/s.png"]
    assert [w for w in widgets(view) if isinstance(w, Gtk.Picture)]


def test_a_step_does_not_read_the_answer_again(monkeypatch) -> None:
    """A long answer takes tens of milliseconds to read, and an agent's
    answer has thousands of steps that add no words to it."""
    from thoth.ui import turn_view

    read: list[str] = []
    parse = turn_view.parse
    monkeypatch.setattr(
        turn_view, "parse", lambda text, style: read.append(text) or parse(text, style)
    )
    turn = Turn("go", "Looking.", State.ANSWERING)
    view = drawn(turn)

    turn.steps.append(Step("read", ("a.py",)))
    view.update(turn, STYLE, None)
    turn.answer += " Found it."
    view.update(turn, STYLE, None)

    assert read == ["Looking.", "Looking. Found it."]
    assert "Looking. Found it." in texts(view)
