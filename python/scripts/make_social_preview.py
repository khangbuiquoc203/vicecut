"""Make docs/brand/social-preview.png, the 1280x640 picture GitHub shows when the repo is shared.

    python python/scripts/make_social_preview.py

The card shows the product itself: the Studio dashboard (docs/images/dashboard.png, from
`make_screenshots.py`) and a phone playing a demo clip with its hook and subtitles. Everything comes
from the demo (invented streamers, a sunset drawn by ffmpeg). Colours are Radix's own scales and the
fonts are Studio's, read from web/node_modules, so `cd web && npm ci` first; also needs ffmpeg and
Playwright's Chromium.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

from vicecut.bootstrap.factories.demo_media import make_demo_clip
from vicecut.bootstrap.factories.demo_samples import SAMPLES

ROOT = Path(__file__).resolve().parents[2]  # <repo>/python/scripts/x.py -> <repo>
OUT = ROOT / "docs" / "brand" / "social-preview.png"
MODULES = ROOT / "web" / "node_modules"
FRAME_AT = "0.6"  # seconds into the clip: the hook and the first subtitle are both on screen

FONTS = (
    ("Be Vietnam Pro", "be-vietnam-pro/files/be-vietnam-pro-{s}-{w}-normal.woff2", (400, 600, 800)),
    ("Source Serif 4", "source-serif-4/files/source-serif-4-{s}-{w}-normal.woff2", (600,)),
    ("JetBrains Mono", "jetbrains-mono/files/jetbrains-mono-{s}-{w}-normal.woff2", (500,)),
)
COLOURS = ("sand", "amber", "orange", "crimson")

PAGE = """<!doctype html><html class="dark"><head><meta charset="utf-8"><style>
{fonts}
* {{ box-sizing: border-box; margin: 0; }}
body {{ width: 1280px; height: 640px; overflow: hidden; position: relative;
  background: var(--sand-1); color: var(--sand-12); font-family: "Be Vietnam Pro"; }}
.glow {{ position: absolute; right: -180px; top: 40px; width: 900px; height: 640px;
  background: radial-gradient(closest-side, var(--orange-a5), transparent); }}
.copy {{ position: absolute; left: 72px; top: 64px; width: 560px; }}
.brand {{ display: flex; align-items: center; gap: 14px; font: 600 30px "Source Serif 4"; }}
.brand img {{ width: 52px; height: 52px; }}
h1 {{ margin-top: 40px; font-size: 54px; font-weight: 800; line-height: 1.08;
  letter-spacing: -0.02em; }}
h1 span {{
  background: linear-gradient(90deg, var(--amber-9), var(--orange-9) 55%, var(--crimson-9));
  -webkit-background-clip: text; color: transparent; display: inline-block; }}
p {{ margin-top: 22px; font-size: 21px; line-height: 1.5; color: var(--sand-11); }}
.chips {{ display: flex; gap: 10px; margin-top: 30px; padding: 0; }}
.chips li {{ list-style: none; padding: 7px 14px; border: 1px solid var(--sand-6);
  border-radius: 999px;
  font-size: 16px; font-weight: 600; color: var(--sand-12); background: var(--sand-2); }}
code {{ position: absolute; left: 72px; bottom: 56px; font: 500 18px "JetBrains Mono";
  color: var(--amber-11); }}
code b {{ color: var(--sand-11); font-weight: 500; }}
.window {{ position: absolute; left: 720px; top: 92px; width: 760px; border-radius: 14px;
  overflow: hidden; border: 1px solid var(--sand-6); box-shadow: 0 30px 80px var(--black-a9); }}
.window img {{ display: block; width: 100%; }}
.phone {{ position: absolute; left: 646px; top: 176px; width: 232px; height: 412px; padding: 8px;
  border-radius: 34px; background: var(--sand-3); border: 1px solid var(--sand-7);
  box-shadow: 0 30px 70px var(--black-a10); }}
.phone img {{ display: block; width: 100%; height: 100%; object-fit: cover; border-radius: 26px; }}
</style>{colours}</head><body>
<div class="glow"></div>
<div class="copy">
  <div class="brand"><img src="{emblem}" alt="">ViceCut</div>
  <h1>Viral GTA VI moments,<br><span>cut for TikTok.</span></h1>
  <p>Local AI watches Vietnamese streams, finds the moments worth sharing and renders 9:16 clips
  with word-by-word subtitles.</p>
  <ul class="chips"><li>Whisper + Ollama</li><li>Runs on your PC</li><li>Open source</li></ul>
</div>
<code><b>$</b> pipx install vicecut</code>
<div class="window"><img src="{dashboard}" alt=""></div>
<div class="phone"><img src="{frame}" alt=""></div>
</body></html>"""


def font_faces() -> str:
    faces = []
    for family, pattern, weights in FONTS:
        for weight in weights:
            for subset in ("latin", "vietnamese"):
                url = (MODULES / "@fontsource" / pattern.format(s=subset, w=weight)).as_uri()
                faces.append(
                    f'@font-face {{ font-family: "{family}"; font-weight: {weight}; '
                    f'src: url("{url}") format("woff2"); }}'
                )
    return "\n".join(faces)


def colour_links() -> str:
    tokens = MODULES / "@radix-ui" / "themes" / "tokens"
    # base.css holds the black alpha scale used for the shadows
    files = [tokens / "base.css", *(tokens / "colors" / f"{name}.css" for name in COLOURS)]
    return "".join(f'<link rel="stylesheet" href="{file.as_uri()}">' for file in files)


def clip_frame(work: Path) -> Path:
    """One frame of a demo clip: the sunset, the hook on top and a subtitle."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise SystemExit("ffmpeg is needed for the clip frame")
    channel, hook, *_ = SAMPLES[0]
    clip, frame = work / "clip.mp4", work / "frame.png"
    if not make_demo_clip(clip, 0, hook, channel):
        raise SystemExit("could not render the demo clip")
    subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-ss", FRAME_AT, "-i", str(clip), "-frames:v", "1",
         str(frame)],
        check=True, timeout=60,
    )  # fmt: skip
    return frame


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        work = Path(tmp)
        page_file = work / "card.html"
        html = PAGE.format(
            fonts=font_faces(),
            colours=colour_links(),
            emblem=(ROOT / "web" / "public" / "icon-512.png").as_uri(),
            dashboard=(ROOT / "docs" / "images" / "dashboard.png").as_uri(),
            frame=clip_frame(work).as_uri(),
        )
        page_file.write_text(html, encoding="utf-8")
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 640})
        page.goto(page_file.as_uri())
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(300)
        page.screenshot(path=str(OUT))
        browser.close()
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
