from math import ceil
from pathlib import Path

from osiris.platform import CommandRunner
from osiris.platform.process import CommandError

from thoth.media.domain.no_stills import NoStills
from thoth.media.domain.still import Still

#: The most stills one video gives, and about how many seconds apart.
MOST, APART = 10, 3
#: The widest a still is; opencode shrinks larger pictures anyway.
WIDEST = 1280


class FfmpegStills:
    """Stills of a video, made by ffmpeg and timed with ffprobe."""

    def __init__(self, runner: CommandRunner) -> None:
        self._runner = runner

    def stills(self, video: Path, into: Path) -> tuple[float, tuple[Still, ...]]:
        length = self._length(video)
        if not length > 0:
            raise NoStills(f"{video} has no length")
        count = min(MOST, ceil(length / APART))
        stills = tuple(
            Still(into / f"still-{n + 1:02}.jpg", length * (n + 0.5) / count)
            for n in range(count)
        )
        made = tuple(still for still in stills if self._made(video, still))
        if not made:
            raise NoStills(f"ffmpeg made no stills of {video}")
        return length, made

    def _length(self, video: Path) -> float:
        """The length in the header or, for a video recorded as a stream with
        none there, the time of its last frame."""
        try:
            header = self._runner.capture(
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(video),
            ).strip()  # fmt: skip
            if header not in ("", "N/A"):
                return float(header)
            frames = self._runner.capture(
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "packet=pts_time", "-of", "csv=p=0", str(video),
            ).split()  # fmt: skip
            # From the first frame: a recording may start after 0.
            return float(frames[-1]) - float(frames[0]) if frames else 0.0
        except (CommandError, OSError, ValueError) as error:
            raise NoStills(str(error)) from error

    def _made(self, video: Path, still: Still) -> bool:
        """Whether ffmpeg made ``still``: past the last frame there is none,
        when the sound of a recording runs on past its picture."""
        try:
            self._runner.run(
                "ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", f"{still.at:.3f}",
                "-i", str(video), "-frames:v", "1",
                "-vf", f"scale=w='min({WIDEST},iw)':h=-2", str(still.path),
                quiet=True,
            )  # fmt: skip
        except CommandError, OSError:
            return False
        return still.path.is_file() and still.path.stat().st_size > 0
