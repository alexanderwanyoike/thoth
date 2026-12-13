"""A model chosen through the service reaches the live Conversation that
Screens take their snapshots from."""

from concurrent.futures import ThreadPoolExecutor


def test_a_chosen_model_is_in_play_on_the_services_conversation(
    tmp_path, monkeypatch
) -> None:
    """Review of PR 197: a Screen's snapshot named the model that last
    answered over the one just chosen, and the effort panel reopened at it."""
    from osiris.platform import FakeIdentity, RealFileSystem

    from tests.fake_notices import SilentNotices
    from tests.gtk.test_socket_transport import pump_until
    from tests.waiting_service_fixture import WaitingEngine
    from thoth.bootstrap import runtime as assembly
    from thoth.bootstrap.connection import Connected, EngineConnection
    from thoth.bootstrap.not_connected import NotConnected
    from thoth.engine import ModelRef

    monkeypatch.setattr(EngineConnection, "run", EngineConnection.run_once)
    monkeypatch.setattr(assembly, "RECONNECT_SECONDS", 0)
    monkeypatch.setattr(assembly, "agent_environment", lambda _: {})
    home = tmp_path / "home"
    home.mkdir()
    (tmp_path / "pending").touch()
    engine = WaitingEngine(tmp_path, "form", False)
    engine.events = lambda on_ready: (on_ready(), iter(()))[1]
    runtime = assembly.build_runtime(
        RealFileSystem(),
        FakeIdentity(home=home),
        SilentNotices(),
        connect=lambda: Connected(engine, NotConnected().accounts, 1),
        recover=True,
    )
    with ThreadPoolExecutor(max_workers=1) as worker:
        connected = worker.submit(runtime.client.engine.start)
        assert pump_until(connected.done)
        connected.result()
    assert pump_until(lambda: runtime.client.conversation("ses_prior") is not None)
    model = ModelRef("openai", "gpt-6.2-sol", "low")

    runtime.client.accounts.choose_model("ses_prior", model)

    assert pump_until(
        lambda: runtime.client.conversation("ses_prior").model_in_play(None) == model
    )


def test_a_chosen_model_is_told_to_every_screen_following_it(
    tmp_path, monkeypatch
) -> None:
    """Review of PR 197: only the Screen that chose it showed the new level;
    the others took no snapshot until the next change. A Screen sends each
    change it is told of with a snapshot."""
    from tests.gtk.test_socket_transport import pump_until
    from thoth.bootstrap.not_connected import NotConnected
    from thoth.conversations import ConversationRefreshed
    from thoth.engine import ModelRef

    (tmp_path / "home").mkdir()
    runtime = connected_runtime(tmp_path, monkeypatch, NotConnected().accounts)
    told = []
    runtime.client.subscribe_changes(told.append)

    runtime.client.accounts.choose_model("ses_prior", ModelRef("openai", "gpt", "low"))

    assert pump_until(lambda: ConversationRefreshed("ses_prior") in told)


def connected_runtime(tmp_path, monkeypatch, accounts, *, recover=False):
    """The service's runtime, connected to an Engine with ``accounts``."""
    from osiris.platform import FakeIdentity, RealFileSystem

    from tests.fake_notices import SilentNotices
    from tests.gtk.test_socket_transport import pump_until
    from tests.waiting_service_fixture import WaitingEngine
    from thoth.bootstrap import runtime as assembly
    from thoth.bootstrap.connection import Connected, EngineConnection

    monkeypatch.setattr(EngineConnection, "run", EngineConnection.run_once)
    monkeypatch.setattr(assembly, "RECONNECT_SECONDS", 0)
    monkeypatch.setattr(assembly, "agent_environment", lambda _: {})
    engine = WaitingEngine(tmp_path, "form", False)
    engine.events = lambda on_ready: (on_ready(), iter(()))[1]
    runtime = assembly.build_runtime(
        RealFileSystem(),
        FakeIdentity(home=tmp_path / "home"),
        SilentNotices(),
        connect=lambda: Connected(engine, accounts, 1),
        recover=recover,
    )
    with ThreadPoolExecutor(max_workers=1) as worker:
        connected = worker.submit(runtime.client.engine.start)
        assert pump_until(connected.done)
        connected.result()
    return runtime


def saved(tmp_path, model) -> None:
    from osiris.platform import RealFileSystem

    from thoth.settings import Models, save_models

    (tmp_path / "home").mkdir()
    save_models(RealFileSystem(), tmp_path / "home", Models(model, None))


def test_on_connecting_a_saved_level_the_model_does_not_list_is_dropped(
    tmp_path, monkeypatch
) -> None:
    """Review of PR 197: the model list is read once per connection, not by
    the Engine before every new session."""
    from types import SimpleNamespace

    from thoth.accounts import ModelInfo
    from thoth.engine import ModelRef

    sol = ModelRef("openai", "gpt-6.2-sol")
    saved(tmp_path, sol.at("xhigh"))
    listed = [ModelInfo(sol, "GPT-6.2 Sol", variants=("low", "high"))]

    runtime = connected_runtime(
        tmp_path, monkeypatch, SimpleNamespace(models=lambda: listed)
    )

    assert runtime.client.accounts.settings().default == sol


def test_a_model_list_that_cannot_be_read_does_not_stop_the_connection(
    tmp_path, monkeypatch
) -> None:
    from types import SimpleNamespace

    from osiris.platform import HttpError

    from thoth.engine import ModelRef

    sol = ModelRef("openai", "gpt-6.2-sol", "high")
    saved(tmp_path, sol)

    def unread() -> list[object]:
        raise HttpError(503, "busy")

    runtime = connected_runtime(tmp_path, monkeypatch, SimpleNamespace(models=unread))

    assert runtime.client.accounts.settings().default == sol


def test_a_malformed_model_list_does_not_stop_the_connection(
    tmp_path, monkeypatch
) -> None:
    """Review of PR 197: a list missing a field failed the connection before
    the running Conversations were restored."""
    from types import SimpleNamespace

    from tests.gtk.test_socket_transport import pump_until
    from thoth.engine import ModelRef

    sol = ModelRef("openai", "gpt-6.2-sol", "high")
    saved(tmp_path, sol)
    (tmp_path / "pending").touch()

    def malformed() -> list[object]:
        raise KeyError("providerID")

    runtime = connected_runtime(
        tmp_path, monkeypatch, SimpleNamespace(models=malformed), recover=True
    )

    assert pump_until(lambda: runtime.client.conversation("ses_prior") is not None)
    assert runtime.client.accounts.settings().default == sol
