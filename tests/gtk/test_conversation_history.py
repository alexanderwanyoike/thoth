"""What the window shows of the history it reads."""

from pathlib import Path
from types import SimpleNamespace

from thoth.conversations import (
    Conversation,
    HistoryRead,
    SavedProject,
    SavedProjects,
)
from thoth.ui import conversation_history
from thoth.ui.conversation_history import ConversationHistory
from thoth.ui.history_presenter import ProjectRow

HOME = Path("/home/tester")
TIMER = HOME / "Code" / "timer"
MADE = "2026-12-12T10:00:00+00:00"


def history_reading(read, shown):
    host = SimpleNamespace(
        home=HOME,
        session=None,
        window=lambda: SimpleNamespace(show_history=shown.append),
        background=lambda work, done: done(work()),
        folds=SimpleNamespace(folders=frozenset()),
    )
    client = SimpleNamespace(load_history=lambda: read, history_statuses=dict)
    return ConversationHistory(host, client)


def shown_after_reading(read):
    shown = []
    history_reading(read, shown).load()
    return shown


def test_a_created_project_with_no_conversations_is_shown():
    saved = SavedProjects((SavedProject("Timer", TIMER, MADE),))

    shown = shown_after_reading(HistoryRead([], frozenset(), saved))

    assert [view.projects for view in shown] == [(ProjectRow("Timer", TIMER, ()),)]


def test_the_history_holds_the_saved_projects_of_its_latest_read():
    """The composer offers them to a new Conversation."""
    saved = SavedProjects((SavedProject("Timer", TIMER, MADE),))
    history = history_reading(HistoryRead([], frozenset(), saved), [])

    history.load()

    assert history.projects == saved


def test_creating_a_project_reaches_the_client_off_the_main_loop_then_reloads():
    pending, done = [], []
    host = SimpleNamespace(
        background=lambda work, then: pending.append((work, then)),
        load_history=lambda: done.append("reloaded"),
    )
    client = SimpleNamespace(
        create_project=lambda name, folder: done.append((name, folder))
    )

    ConversationHistory(host, client).create_project("Timer", TIMER)
    assert done == []
    for work, then in pending:
        then(work())

    assert done == [("Timer", str(TIMER)), "reloaded"]


def test_asking_for_a_project_shows_the_dialog_over_the_window(monkeypatch):
    window, presented, creates = object(), [], []

    def dialog(_choose_folder, create, home=None):
        creates.append(create)
        return SimpleNamespace(present=presented.append)

    monkeypatch.setattr(conversation_history, "new_project_dialog", dialog)
    created = []
    host = SimpleNamespace(
        window=lambda: window,
        home=HOME,
        conversation=None,
        background=lambda work, done: done(work()),
        load_history=lambda: None,
    )
    client = SimpleNamespace(
        create_project=lambda name, folder: created.append((name, folder))
    )

    ConversationHistory(host, client).ask_to_create_project()
    (create,) = creates
    create("Timer", TIMER)

    assert presented == [window]
    assert created == [("Timer", str(TIMER))]


def test_the_new_project_dialog_knows_the_persons_home(monkeypatch):
    homes = []

    def dialog(_choose_folder, _create, home=None):
        homes.append(home)
        return SimpleNamespace(present=lambda _window: None)

    monkeypatch.setattr(conversation_history, "new_project_dialog", dialog)
    host = SimpleNamespace(window=object, home=HOME, conversation=None)

    ConversationHistory(host, None).ask_to_create_project()

    assert homes == [HOME]


def test_a_project_asked_for_from_the_composer_is_handed_back_once_saved(
    monkeypatch,
):
    creates, done = [], []

    def dialog(_choose_folder, create, home=None):
        creates.append(create)
        return SimpleNamespace(present=lambda _window: None)

    monkeypatch.setattr(conversation_history, "new_project_dialog", dialog)
    host = SimpleNamespace(
        window=object,
        home=HOME,
        conversation=Conversation(),
        background=lambda work, then: then(work()),
        load_history=lambda: done.append("reloaded"),
    )
    client = SimpleNamespace(
        create_project=lambda name, folder: done.append((name, folder))
    )

    ConversationHistory(host, client).ask_to_create_project(then=done.append)
    (create,) = creates
    create("Timer", TIMER)

    assert done == [("Timer", str(TIMER)), TIMER, "reloaded"]


def test_a_project_saved_after_the_person_moved_on_starts_nothing(monkeypatch):
    """Review of PR 182: the save can return after the person opened
    another Conversation, which must stay on screen."""
    creates, pending, started, reloads = [], [], [], []

    def dialog(_choose_folder, create, home=None):
        creates.append(create)
        return SimpleNamespace(present=lambda _window: None)

    monkeypatch.setattr(conversation_history, "new_project_dialog", dialog)
    host = SimpleNamespace(
        window=object,
        home=HOME,
        conversation=Conversation(),
        background=lambda work, then: pending.append((work, then)),
        load_history=lambda: reloads.append("reloaded"),
    )
    client = SimpleNamespace(create_project=lambda _name, _folder: None)

    ConversationHistory(host, client).ask_to_create_project(then=started.append)
    (create,) = creates
    create("Timer", TIMER)
    host.conversation = Conversation(session="ses_old")
    for work, then in pending:
        then(work())

    assert started == []
    assert reloads == ["reloaded"]


def test_a_project_saved_after_the_first_message_starts_nothing(monkeypatch):
    """The person can send before the save returns; that Conversation has
    begun in its own folder and stays."""
    creates, pending, started = [], [], []

    def dialog(_choose_folder, create, home=None):
        creates.append(create)
        return SimpleNamespace(present=lambda _window: None)

    monkeypatch.setattr(conversation_history, "new_project_dialog", dialog)
    host = SimpleNamespace(
        window=object,
        home=HOME,
        conversation=Conversation(),
        background=lambda work, then: pending.append((work, then)),
        load_history=lambda: None,
    )
    client = SimpleNamespace(create_project=lambda _name, _folder: None)

    ConversationHistory(host, client).ask_to_create_project(then=started.append)
    (create,) = creates
    create("Timer", TIMER)
    host.conversation.session = "ses_sent"
    for work, then in pending:
        then(work())

    assert started == []


def test_a_project_saved_after_a_refused_first_message_starts_nothing(monkeypatch):
    """Review of PR 182, round 2: an ask the Engine refused leaves a turn
    and no session, and that question and its error must stay."""
    creates, pending, started = [], [], []

    def dialog(_choose_folder, create, home=None):
        creates.append(create)
        return SimpleNamespace(present=lambda _window: None)

    monkeypatch.setattr(conversation_history, "new_project_dialog", dialog)
    host = SimpleNamespace(
        window=object,
        home=HOME,
        conversation=Conversation(),
        background=lambda work, then: pending.append((work, then)),
        load_history=lambda: None,
    )
    client = SimpleNamespace(create_project=lambda _name, _folder: None)

    ConversationHistory(host, client).ask_to_create_project(then=started.append)
    (create,) = creates
    create("Timer", TIMER)
    host.conversation.turns.append(object())
    for work, then in pending:
        then(work())

    assert started == []
