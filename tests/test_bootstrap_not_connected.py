"""Until the Engine connects, a stand-in takes its place: it lists nothing,
does nothing, and refuses only what needs a running service."""

from collections.abc import Callable
from pathlib import Path

import pytest

from thoth.bootstrap.not_connected import EngineNotConnected, NotConnected
from thoth.bootstrap.not_connected.accounts import NotConnectedAccounts
from thoth.bootstrap.not_connected.engine import NotConnectedEngine
from thoth.engine import ModelRef, Question, Reply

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


@pytest.mark.parametrize(
    "call",
    [
        lambda engine: engine.send("ses_1", Question("hello")),
        lambda engine: engine.events(),
        lambda engine: engine.revert("ses_1", "msg_1"),
        lambda engine: engine.where("ses_1"),
        lambda engine: engine.action("osiris", "apply_theme"),
        lambda engine: engine.context_use("ses_1"),
    ],
)
def test_the_stand_in_engine_refuses_what_needs_a_service(
    call: Callable[[NotConnectedEngine], object],
) -> None:
    with pytest.raises(EngineNotConnected):
        call(NotConnected().engine)


@pytest.mark.parametrize(
    "call",
    [
        lambda accounts: accounts.connect_key("openai", "sk-test"),
        lambda accounts: accounts.start_sign_in("openai", "oauth"),
        lambda accounts: accounts.sign_in_state("openai", "att_1"),
        lambda accounts: accounts.finish_sign_in("openai", "att_1", None),
        lambda accounts: accounts.connector_sign_in("wiki"),
    ],
)
def test_the_stand_in_accounts_refuse_to_sign_in(
    call: Callable[[NotConnectedAccounts], object],
) -> None:
    with pytest.raises(EngineNotConnected):
        call(NotConnected().accounts)


def test_the_stand_in_engine_takes_each_command_and_does_nothing() -> None:
    engine = NotConnected().engine

    engine.withdraw("ses_1", "msg_1")
    engine.reply("ses_1", "per_1", Reply.ONCE, "")
    engine.answer_form("ses_1", "form_1", {})
    engine.keep_revert("ses_1")
    engine.cancel_revert("ses_1")
    engine.stop("ses_1")
    engine.cut_in("ses_1")
    engine.switch_model("ses_1", ModelRef("openai", "gpt"))
    engine.rename("ses_1", "A title")
    engine.archive("ses_1")
    engine.delete("ses_1")
    engine.move("ses_1", HOME)
    engine.attach_tools("osiris", ["osiris-tools"], HOME)
    engine.remove_saved_rule("rule_1")

    assert engine.conversations() == []


def test_the_stand_in_cannot_say_how_it_takes_a_video() -> None:
    from pathlib import Path

    from thoth.engine import Attachment

    video = Attachment("v1", "video/webm", "bug.webm", Path("/kept/v1"), 9)
    with pytest.raises(EngineNotConnected):
        NotConnected().engine.as_stills(video)
