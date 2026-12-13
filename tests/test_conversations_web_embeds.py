import threading
from pathlib import Path

import pytest
from osiris.platform import FakeHttpClient, HttpError, RealFileSystem

from thoth.conversations.adapters.web_embeds import WebEmbeds

SHOT = "https://example.test/shot.png"
PNG = b"\x89PNG\r\n\x1a\npixels"


def test_a_picture_on_the_web_is_kept_where_the_window_can_draw_it(
    tmp_path: Path,
) -> None:
    http = FakeHttpClient(downloads={SHOT: PNG})

    kept = WebEmbeds(http, RealFileSystem(), tmp_path).fetched(SHOT)

    assert kept.read_bytes() == PNG
    assert kept.is_relative_to(tmp_path / ".cache/osiris/harness/embeds")


def test_a_kept_picture_is_not_downloaded_again(tmp_path: Path) -> None:
    """An answer is drawn again on every restyle and every reopening."""
    http = FakeHttpClient(downloads={SHOT: PNG})
    embeds = WebEmbeds(http, RealFileSystem(), tmp_path)
    first = embeds.fetched(SHOT)
    http.downloads.clear()

    assert embeds.fetched(SHOT) == first


@pytest.mark.parametrize(
    "address",
    ("http://example.test/shot.png", "file:///home/tester/.ssh/id_ed25519"),
    ids=("http", "file"),
)
def test_only_an_https_address_is_fetched(tmp_path: Path, address: str) -> None:
    """A Screen names the address, so the service must not fetch whatever it
    is told."""
    http = FakeHttpClient(downloads={address: PNG})
    with pytest.raises(ValueError, match=r"^Only https addresses are shown"):
        WebEmbeds(http, RealFileSystem(), tmp_path).fetched(address)


def test_what_cannot_be_downloaded_says_why(tmp_path: Path) -> None:
    """As the port promises, in process as over the socket: a ValueError
    with the reason, which the window shows in place of the picture."""
    http = FakeHttpClient(replies={}, downloads={})
    http.download = lambda url, limit: (_ for _ in ()).throw(
        HttpError(404, "<html><title>404 Not Found</title></html>")
    )
    with pytest.raises(ValueError) as refused:
        WebEmbeds(http, RealFileSystem(), tmp_path).fetched(SHOT)
    assert str(refused.value) == "HTTP 404"


def test_a_download_with_no_status_gives_the_clients_reason(tmp_path: Path) -> None:
    """Status 0 means no answer, too large or cut off; the client says which."""
    http = FakeHttpClient(replies={}, downloads={})
    http.download = lambda url, limit: (_ for _ in ()).throw(
        HttpError(0, f"larger than {limit} bytes")
    )
    with pytest.raises(ValueError) as refused:
        WebEmbeds(http, RealFileSystem(), tmp_path).fetched(SHOT)
    assert str(refused.value) == "larger than 67108864 bytes"


def test_a_page_that_is_not_a_picture_or_a_video_is_not_kept(tmp_path: Path) -> None:
    """A site can answer 200 with an error page; kept, it would stand in for
    the picture after the site is fixed."""
    http = FakeHttpClient(downloads={SHOT: b"<!doctype html><title>Sorry</title>"})
    embeds = WebEmbeds(http, RealFileSystem(), tmp_path)
    with pytest.raises(ValueError, match=r"^This is not a picture or a video$"):
        embeds.fetched(SHOT)

    http.downloads[SHOT] = PNG
    assert embeds.fetched(SHOT).read_bytes() == PNG


@pytest.mark.parametrize(
    "body",
    (
        b"\xff\xd8\xff\xe0jpeg",
        b"GIF89agif",
        b"RIFF\x00\x00\x00\x00WEBPVP8 ",
        b"BMbitmap",
        b'<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg"/>',
        b"\x00\x00\x00\x18ftypmp42",
        b"\x1a\x45\xdf\xa3webm",
        b"OggSogg",
    ),
    ids=("jpeg", "gif", "webp", "bmp", "svg", "mp4", "webm", "ogg"),
)
def test_each_kind_an_answer_shows_is_kept(tmp_path: Path, body: bytes) -> None:
    http = FakeHttpClient(downloads={SHOT: body})
    assert (
        WebEmbeds(http, RealFileSystem(), tmp_path).fetched(SHOT).read_bytes() == body
    )


class FullDisk(RealFileSystem):
    """Writes half of what it is given, then fails, as a full disk does."""

    def write_bytes(self, path: Path, data: bytes) -> None:
        super().write_bytes(path, data[: len(data) // 2])
        raise OSError(28, "No space left on device")


def test_a_picture_cut_off_while_kept_is_downloaded_again(tmp_path: Path) -> None:
    http = FakeHttpClient(downloads={SHOT: PNG})
    with pytest.raises(OSError, match="No space"):
        WebEmbeds(http, FullDisk(), tmp_path).fetched(SHOT)

    kept = WebEmbeds(http, RealFileSystem(), tmp_path).fetched(SHOT)
    assert kept.read_bytes() == PNG


def test_an_address_asked_for_twice_at_once_is_downloaded_once(tmp_path: Path) -> None:
    """A restyle draws an answer again while its pictures are still coming."""
    started, release = threading.Event(), threading.Event()
    downloads: list[str] = []

    def download(url: str, limit: int) -> bytes:
        downloads.append(url)
        started.set()
        release.wait(5)
        return PNG

    http = FakeHttpClient(replies={}, downloads={})
    http.download = download
    embeds = WebEmbeds(http, RealFileSystem(), tmp_path)
    first = threading.Thread(target=embeds.fetched, args=(SHOT,))
    second = threading.Thread(target=embeds.fetched, args=(SHOT,))
    first.start()
    started.wait(5)
    second.start()
    second.join(0.2)
    release.set()
    first.join(5)
    second.join(5)

    assert downloads == [SHOT]
