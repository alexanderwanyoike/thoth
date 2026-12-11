"""Adapters satisfy the ports the rest of the code depends on."""

from __future__ import annotations

from osiris.platform import FakeHttpClient

from thoth.accounts import Accounts
from thoth.accounts.adapters.opencode import OpencodeAccounts
from thoth.engine import Engine
from thoth.engine.adapters.opencode import OpencodeEngine, Service, ServiceClient

SERVICE = Service("http://127.0.0.1:1", "secret")


def test_the_opencode_engine_is_an_engine() -> None:
    assert isinstance(OpencodeEngine(ServiceClient(FakeHttpClient(), SERVICE)), Engine)


def test_opencode_accounts_are_accounts() -> None:
    assert isinstance(
        OpencodeAccounts(ServiceClient(FakeHttpClient(), SERVICE)), Accounts
    )
