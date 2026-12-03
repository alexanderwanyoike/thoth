"""FAL as the tool server reaches it: through the saved key and the daily limit."""

from __future__ import annotations

import base64
from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest
from osiris.platform import FakeFileSystem, FakeHttpClient, HttpError

from thoth.bootstrap.tools import connected_fal
from thoth.media.adapters.connected import ConnectedFal
from thoth.media.adapters.fal import RUN
from thoth.media.adapters.key import save_fal_key
from thoth.media.adapters.limit import USAGE_FILE
from thoth.media.adapters.limit_setting import set_daily_limit
from thoth.media.adapters.model_setting import DEFAULT_IMAGE_MODEL
from thoth.media.domain.error import MediaError
from thoth.media.domain.model_spec import ModelSpec

HOME = Path("/home/tester")
MONDAY = date(2026, 11, 23)
ENDPOINT = f"{RUN}/{DEFAULT_IMAGE_MODEL}"
ANSWER = {
    "images": [{"url": "data:image/png;base64," + base64.b64encode(b"p").decode()}],
    "has_nsfw_concepts": [False],
}


def any_model(model: str) -> ModelSpec:
    return ModelSpec(model, frozenset({"prompt"}))


def connected(
    files: FakeFileSystem,
    http: FakeHttpClient,
    spec: Callable[[str], ModelSpec] = any_model,
) -> ConnectedFal:
    return connected_fal(files, HOME, http, spec, lambda: MONDAY)


def test_without_a_key_nothing_is_sent_or_counted() -> None:
    files, http = FakeFileSystem(), FakeHttpClient()

    with pytest.raises(MediaError, match="Settings"):
        connected(files, http).make("A forest", DEFAULT_IMAGE_MODEL)

    assert http.requests == []
    assert not files.exists(HOME / USAGE_FILE)


def test_without_a_key_the_person_is_told_so_even_at_the_limit() -> None:
    """The key is checked before the limit, so the reason given is the real
    one, and nothing is counted."""
    files, http = FakeFileSystem(), FakeHttpClient()
    set_daily_limit(files, HOME, 0)

    with pytest.raises(MediaError, match="not connected"):
        connected(files, http).make("A forest", DEFAULT_IMAGE_MODEL)

    assert not files.exists(HOME / USAGE_FILE)


def test_without_a_key_nothing_is_counted_against_a_limit() -> None:
    files, http = FakeFileSystem(), FakeHttpClient()
    set_daily_limit(files, HOME, 1)

    with pytest.raises(MediaError, match="not connected"):
        connected(files, http).make("A forest", DEFAULT_IMAGE_MODEL)

    assert not files.exists(HOME / USAGE_FILE)


def test_with_a_key_and_no_limit_a_picture_is_made_and_nothing_is_counted() -> None:
    files = FakeFileSystem()
    http = FakeHttpClient(replies={("POST", ENDPOINT): ANSWER})
    save_fal_key(files, HOME, "a-key")

    assert connected(files, http).make("A forest", DEFAULT_IMAGE_MODEL) == b"p"

    assert not files.exists(HOME / USAGE_FILE)


def test_a_named_model_is_the_one_asked() -> None:
    files = FakeFileSystem()
    named = f"{RUN}/vendor/named"
    http = FakeHttpClient(replies={("POST", named): ANSWER})
    save_fal_key(files, HOME, "a-key")

    assert connected(files, http).make("A forest", "vendor/named") == b"p"

    assert http.requests[0][1] == named


def test_a_limit_the_person_set_is_counted_and_holds() -> None:
    files = FakeFileSystem()
    http = FakeHttpClient(replies={("POST", ENDPOINT): ANSWER})
    save_fal_key(files, HOME, "a-key")
    set_daily_limit(files, HOME, 1)
    fal = connected(files, http)

    fal.make("One", DEFAULT_IMAGE_MODEL)
    with pytest.raises(MediaError, match="limit of 1"):
        fal.make("Two", DEFAULT_IMAGE_MODEL)

    assert files.read(HOME / USAGE_FILE) == "2026-11-23\n"
    assert len(http.requests) == 1


def test_a_refused_model_does_not_use_up_a_daily_picture() -> None:
    def spec(model: str) -> ModelSpec:
        if model == "vendor/refused":
            raise MediaError("vendor/refused is not an image model FAL offers")
        return any_model(model)

    files = FakeFileSystem()
    http = FakeHttpClient(replies={("POST", ENDPOINT): ANSWER})
    save_fal_key(files, HOME, "a-key")
    set_daily_limit(files, HOME, 1)
    fal = connected(files, http, spec)

    with pytest.raises(MediaError, match="not an image model"):
        fal.make("One", "vendor/refused")

    assert fal.make("Two", DEFAULT_IMAGE_MODEL) == b"p"


def test_a_failed_request_still_counts_because_it_may_have_been_billed() -> None:
    files = FakeFileSystem()
    http = FakeHttpClient(replies={("POST", ENDPOINT): HttpError(500, "no")})
    save_fal_key(files, HOME, "a-key")
    set_daily_limit(files, HOME, 1)
    fal = connected(files, http)

    with pytest.raises(MediaError, match="could not make"):
        fal.make("One", DEFAULT_IMAGE_MODEL)
    with pytest.raises(MediaError, match="limit of 1"):
        fal.make("Two", DEFAULT_IMAGE_MODEL)

    assert len(http.requests) == 1
