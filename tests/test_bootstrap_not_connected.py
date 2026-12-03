"""Until the Engine connects, a stand-in takes its place: it lists nothing,
does nothing, and refuses only what needs a running service."""

from pathlib import Path

import pytest

from thoth.bootstrap.not_connected import EngineNotConnected, NotConnected

HOME = Path("/home/tester")


def test_the_stand_in_engine_lists_nothing() -> None:
    engine = NotConnected().engine

    assert engine.conversations() == []
    assert engine.history("ses_1") == []
    assert engine.skills(HOME) == []
    assert engine.skill_details(HOME) == []
    assert engine.connector_states(HOME) == {}
    assert engine.resources(HOME) == []
    assert engine.saved_rules() == []
    assert engine.waiting("ses_1") == []
    assert engine.has_tools("osiris", HOME) is False


def test_the_stand_in_accounts_list_no_providers_or_models() -> None:
    accounts = NotConnected().accounts

    assert accounts.providers() == []
    assert accounts.models() == []


def test_the_stand_in_refuses_to_start_a_session() -> None:
    with pytest.raises(EngineNotConnected):
        NotConnected().engine.start(None, HOME)


def test_the_stand_in_is_no_service() -> None:
    connection = NotConnected()

    assert connection.pid is None
    assert connection.restarted is False
