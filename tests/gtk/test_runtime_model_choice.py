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
