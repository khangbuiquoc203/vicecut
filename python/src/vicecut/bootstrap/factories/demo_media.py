"""Short synthetic videos for the demo clips, so cards, the player and the screenshots look like
what ViceCut makes: a 9:16 clip with a hook on top, word-by-word subtitles and the streamer credit.

The picture is invented and drawn by ffmpeg alone (a sunset sky in the logo's colours, a city
skyline, a passing car): no game footage and no stream, so nothing belongs to anyone else.
"""

from __future__ import annotations

import logging
import random
import shutil
import subprocess
import tempfile
import textwrap
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

WIDTH, HEIGHT = 360, 640
SECONDS = 4
ROAD_Y = 602
_TIMEOUT_S = 60
# <repo>/python/src/vicecut/bootstrap/factories/demo_media.py -> <repo>/assets
_REPO = Path(__file__).resolve().parents[5]
_FONT = _REPO / "assets" / "fonts" / "BeVietnamPro-ExtraBold.ttf"

# Sky colours, top to horizon: dusk purples into the logo's pinks, oranges and yellows.
PALETTES = (
    ("0x2b1055", "0xf848a8", "0xf8a838"),
    ("0x0f1c3f", "0x6a3fa0", "0xf87838"),
    ("0x3a1c4a", "0xf87838", "0xf8c808"),
    ("0x090a1f", "0x3b1d6e", "0xf848a8"),
    ("0x1f1235", "0xf85848", "0xf8c808"),
    ("0x170b2e", "0x7b2f8f", "0xf87838"),
)
# Subtitles, a short line and the shouted word, three per clip as the speech goes on.
SUBTITLES = (
    (("ủa alo", "XE ĐÂU"), ("mới đậu", "Ở ĐÂY"), ("trời ơi", "BAY RỒI")),
    (("mười năm", "CHƯA ĐÂM"), ("ai cả", "THẬT ĐÓ"), ("ủa khoan", "ẦM")),
    (("tôi bấm", "NHẦM NÚT"), ("anh em", "ƠI CỨU"), ("thôi xong", "RỒI")),
    (("người yêu", "TÔI ĐÂU"), ("chỉ có", "BÀN PHÍM"), ("thôi kệ", "CHƠI TIẾP")),
    (("50 đồng", "THÔI MÀ"), ("cảm ơn", "ANH NHA"), ("streamer", "KHÓC RỒI")),
    (("tui hông", "SỢ ĐÂU"), ("cái gì", "VẬY TRỜI"), ("chạy", "ĐI ANH EM")),
)


@dataclass(frozen=True, slots=True)
class Building:
    x: int
    width: int
    height: int
    windows: tuple[tuple[int, int], ...]


def hook_lines(hook: str) -> list[str]:
    """The hook broken on words into at most three lines that fit the 9:16 frame."""
    return textwrap.wrap(hook, 18)[:3]


def skyline(index: int) -> tuple[Building, ...]:
    """Buildings along the road, the same for a clip every time, different for each clip."""
    rng = random.Random(index * 7919 + 17)  # noqa: S311 - a fixed layout per clip, not a secret
    buildings: list[Building] = []
    x = 0
    while x < WIDTH:
        width, height = rng.randint(34, 64), rng.randint(70, 210)
        windows = tuple(
            (x + rng.randint(6, width - 12), ROAD_Y - rng.randint(18, height - 10))
            for _ in range(rng.randint(1, 4))
        )
        buildings.append(Building(x, width, height, windows))
        x += width + rng.randint(0, 8)
    return tuple(buildings)


def filter_path(path: Path) -> str:
    """A file path written inside an ffmpeg filter: forward slashes, the drive colon escaped."""
    return "'" + path.as_posix().replace(":", "\\:") + "'"


@dataclass(frozen=True, slots=True)
class DemoScene:
    index: int
    hook: str
    channel: str
    font: Path | None

    @classmethod
    def of(cls, index: int, hook: str, channel: str, font: Path | None) -> DemoScene:
        return cls(index, hook, channel, font)

    def sky(self) -> str:
        top, middle, horizon = PALETTES[self.index % len(PALETTES)]
        return (
            f"gradients=s={WIDTH}x{HEIGHT}:c0={top}:c1={middle}:c2={horizon}:nb_colors=3"
            f":x0=0:y0=0:x1=0:y1={ROAD_Y}:speed=0.00001:d={SECONDS}:r=24"
        )

    def filter_graph(self, workdir: Path) -> str:
        """Sun, skyline, road and car on the sky (input 0), then the texts when there is a font."""
        # A retro sun: a soft-edged disc whose lower half is cut by bands, which sink with it.
        disc = "255*clip((96-hypot(X-100,Y-100))/2,0,1)"
        bands = "if(gt(Y,112)*lt(mod(Y,18),4+(Y-112)/14),0,1)"
        sun = f"[1:v]format=rgba,geq=r=255:g=214:b=96:a='{disc}*{bands}'[sun]"
        sky = "[0:v][sun]overlay=x=80:y='250+t*14'[sky]"
        city = f"[sky]{_city(self.index)}[city]"
        road = "[city][2:v]overlay=x='mod(t*170,440)-50':y=614[road]"
        texts = self._texts(workdir)
        last = f"[road]{texts},format=yuv420p[v]" if texts else "[road]format=yuv420p[v]"
        return ";".join((sun, sky, city, road, last))

    def _texts(self, workdir: Path) -> str:
        if self.font is None:
            return ""
        font = filter_path(self.font)
        _write(
            workdir, "hook.txt", "\n".join(hook_lines(self.hook))
        )  # the whole hook, for reading back
        lines = [
            _text(font, _write(workdir, f"hook{n}.txt", line), f"fontsize=29:y={62 + n * 38}")
            for n, line in enumerate(hook_lines(self.hook))  # one call a line: each is centred
        ]
        for n, (line, shout) in enumerate(SUBTITLES[self.index % len(SUBTITLES)]):
            shown = f"enable='between(t,{n * SECONDS / 3:.2f},{(n + 1) * SECONDS / 3:.2f})'"
            lines.append(
                _text(font, _write(workdir, f"line{n}.txt", line), f"fontsize=24:y=452:{shown}")
            )
            lines.append(
                _text(
                    font,
                    _write(workdir, f"shout{n}.txt", shout),
                    f"fontsize=40:y=484:fontcolor=0xf8d038:{shown}",
                )
            )
        credit = _write(workdir, "credit.txt", f"Nguồn: {self.channel}")
        lines.append(
            f"drawtext=fontfile={font}:textfile={credit}:expansion=none:fontsize=14:fontcolor=white:x=16:y=22:box=1:boxcolor=black@0.5:boxborderw=6"
        )
        return ",".join(lines)


def _city(index: int) -> str:
    """The skyline, its lit windows and the road, as one chain of filled boxes."""
    boxes = []
    for b in skyline(index):
        boxes.append(
            f"drawbox=x={b.x}:y={ROAD_Y - b.height}:w={b.width}:h={b.height}:color=0x150b24:t=fill"
        )
        boxes.extend(
            f"drawbox=x={wx}:y={wy}:w=5:h=7:color=0xffd27a@0.85:t=fill" for wx, wy in b.windows
        )
    boxes.append(f"drawbox=x=0:y={ROAD_Y}:w={WIDTH}:h={HEIGHT - ROAD_Y}:color=0x0b0614:t=fill")
    return ",".join(boxes)


def _write(workdir: Path, name: str, text: str) -> str:
    path = workdir / name
    path.write_text(text, encoding="utf-8")
    return filter_path(path)


def _text(font: str, textfile: str, extra: str) -> str:
    """Centred white text with a black outline, the way a ViceCut hook or subtitle looks."""
    return (
        f"drawtext=fontfile={font}:textfile={textfile}:expansion=none:fontcolor=white"
        f":borderw=3:bordercolor=black:x=(w-text_w)/2:{extra}"
    )


def make_demo_clip(path: Path, index: int, hook: str, channel: str) -> bool:
    """Write the clip; False when ffmpeg is missing or fails (the demo then shows no video)."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    scene = DemoScene.of(index, hook, channel, _FONT if _FONT.is_file() else None)
    with tempfile.TemporaryDirectory(dir=path.parent) as work:
        command = _command(ffmpeg, scene, Path(work), path)
        try:
            subprocess.run(command, capture_output=True, timeout=_TIMEOUT_S, check=True)
        except (OSError, subprocess.SubprocessError):
            log.warning("could not create the demo video %s", path.name)
            return False
    return True


def _command(ffmpeg: str, scene: DemoScene, work: Path, out: Path) -> list[str]:
    return [
        ffmpeg, "-y", "-loglevel", "error",
        "-f", "lavfi", "-i", scene.sky(),
        "-f", "lavfi", "-i", f"color=c=white:s=200x200:d={SECONDS}:r=24",
        "-f", "lavfi", "-i", f"color=c=0xfff1c1:s=50x4:d={SECONDS}:r=24",
        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
        "-filter_complex", scene.filter_graph(work), "-map", "[v]", "-map", "3:a",
        "-t", str(SECONDS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", "-movflags", "+faststart", str(out),
    ]  # fmt: skip
