"""Stills from a video for an Engine that gives the model no video (card 7
of "Images and videos in Conversations")."""

import shutil
import subprocess
from pathlib import Path

import pytest
from osiris.platform import FakeRunner, SubprocessRunner
from osiris.platform.process import CommandError, Result

from thoth.media import NoStills, Still
from thoth.media.adapters.ffmpeg_stills import FfmpegStills

VIDEO = Path("/kept/v1")
PROBE = (
    "ffprobe -v error -show_entries format=duration "
    "-of default=noprint_wrappers=1:nokey=1 /kept/v1"
)


class Ffmpeg(FakeRunner):
    """A runner whose ffmpeg writes the still it was asked for, as the real
    one does."""

    def run(self, *argv: str, check: bool = True, quiet: bool = False) -> Result:
        result = super().run(*argv, check=check, quiet=quiet)
        if argv[0] == "ffmpeg":
            Path(argv[-1]).write_bytes(b"jpeg")
        return result


def runner(length: str) -> Ffmpeg:
    return Ffmpeg(results={PROBE: Result((), 0, length + "\n")})


def test_a_long_video_gives_ten_stills_spread_over_it(tmp_path: Path) -> None:
    run = runner("83.0")

    length, stills = FfmpegStills(run).stills(VIDEO, tmp_path)

    assert length == 83.0
    assert [still.at for still in stills] == [
        pytest.approx(83.0 * (n + 0.5) / 10) for n in range(10)
    ]
    assert [still.path for still in stills] == [
        tmp_path / f"still-{n + 1:02}.jpg" for n in range(10)
    ]


def test_a_short_video_gives_one_still_every_few_seconds(tmp_path: Path) -> None:
    _length, stills = FfmpegStills(runner("7.5")).stills(VIDEO, tmp_path)

    assert len(stills) == 3


def test_each_still_is_one_frame_at_most_1280_wide(tmp_path: Path) -> None:
    """ffmpeg reads keys from a terminal unless told not to, and Thoth started
    from one would hand it the person's typing (review of #198)."""
    run = runner("2.0")

    FfmpegStills(run).stills(VIDEO, tmp_path)

    assert run.calls[-1].argv == (
        "ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", "1.000", "-i", "/kept/v1",
        "-frames:v", "1", "-vf", "scale=w='min(1280,iw)':h=-2",
        str(tmp_path / "still-01.jpg"),
    )  # fmt: skip


@pytest.mark.parametrize("length", ("", "N/A", "0", "-3"))
def test_a_video_with_no_length_gives_no_stills(tmp_path: Path, length: str) -> None:
    with pytest.raises(NoStills):
        FfmpegStills(runner(length)).stills(VIDEO, tmp_path)


def test_a_video_ffmpeg_cannot_read_gives_no_stills(tmp_path: Path) -> None:
    run = FakeRunner(results={"ffprobe": CommandError(["ffprobe"], 1, "bad")})

    with pytest.raises(NoStills):
        FfmpegStills(run).stills(VIDEO, tmp_path)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_ffmpeg_makes_the_stills_of_a_real_video(tmp_path: Path) -> None:
    video = tmp_path / "clip.webm"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
         "testsrc2=size=1920x1080:rate=10:duration=6", str(video)],
        check=True,
    )  # fmt: skip
    into = tmp_path / "stills"
    into.mkdir()

    length, stills = FfmpegStills(SubprocessRunner()).stills(video, into)

    assert length == pytest.approx(6.0, abs=0.2)
    assert len(stills) == 2
    assert all(still.path.stat().st_size > 0 for still in stills)
    assert Still is type(stills[0])


def test_a_still_ffmpeg_cannot_make_gives_no_stills(tmp_path: Path) -> None:
    """Written after the code."""
    run = runner("2.0")
    run.results["ffmpeg"] = CommandError(["ffmpeg"], 1, "bad frame")

    with pytest.raises(NoStills):
        FfmpegStills(run).stills(VIDEO, tmp_path)


def test_a_machine_with_no_ffmpeg_gives_no_stills(tmp_path: Path) -> None:
    """Review of #198: a missing ffprobe raised past Ask, so the question
    failed with no reason."""
    run = FakeRunner(
        results={"ffprobe": FileNotFoundError(2, "No such file", "ffprobe")}
    )

    with pytest.raises(NoStills):
        FfmpegStills(run).stills(VIDEO, tmp_path)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_a_video_with_no_length_in_its_header_still_gives_stills(
    tmp_path: Path,
) -> None:
    """Review of #198: a WebM written as a stream, as a browser records one,
    has no length in its header, and it was refused."""
    video = tmp_path / "recorded.webm"
    with video.open("wb") as out:
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
             "testsrc2=size=320x240:rate=10:duration=7", "-f", "webm", "pipe:1"],
            check=True, stdout=out,
        )  # fmt: skip
    into = tmp_path / "stills"
    into.mkdir()

    length, stills = FfmpegStills(SubprocessRunner()).stills(video, into)

    assert length == pytest.approx(7.0, abs=0.3)
    assert len(stills) == 3
    assert all(still.path.stat().st_size > 0 for still in stills)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_stills_past_the_last_frame_are_left_out_not_the_whole_video(
    tmp_path: Path,
) -> None:
    """Review of #198: a recording whose sound runs on past its picture has
    no frame at the later times, and one missing still refused them all."""
    video = tmp_path / "talk.webm"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
         "testsrc2=size=320x240:rate=10:duration=2", "-f", "lavfi", "-i",
         "sine=duration=12", str(video)],
        check=True,
    )  # fmt: skip
    into = tmp_path / "stills"
    into.mkdir()

    _length, stills = FfmpegStills(SubprocessRunner()).stills(video, into)

    assert len(stills) == 1
    assert stills[0].at < 2
    assert stills[0].path.stat().st_size > 0


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_a_stream_recording_that_starts_late_is_timed_from_its_start(
    tmp_path: Path,
) -> None:
    """Review of #198, round 2: timed by its last frame alone, a recording
    whose first frame is at 30 s read twice its length."""
    video = tmp_path / "late.webm"
    with video.open("wb") as out:
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
             "testsrc2=size=320x240:rate=10:duration=7", "-output_ts_offset", "30",
             "-f", "webm", "pipe:1"],
            check=True, stdout=out,
        )  # fmt: skip
    into = tmp_path / "stills"
    into.mkdir()

    length, stills = FfmpegStills(SubprocessRunner()).stills(video, into)

    assert length == pytest.approx(7.0, abs=0.3)
    assert len(stills) == 3


def test_a_still_an_older_ffmpeg_did_not_write_is_left_out(tmp_path: Path) -> None:
    """Review of #198, round 2: an older ffmpeg exits 0 past the last frame
    and writes nothing; the plain fake does the same. Written after the code."""
    run = FakeRunner(results={PROBE: Result((), 0, "2.0\n")})

    with pytest.raises(NoStills):
        FfmpegStills(run).stills(VIDEO, tmp_path)
