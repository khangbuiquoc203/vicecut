"""Regenerate the screenshots and the demo GIFs in docs/images from `vicecut serve --demo`.

    python python/scripts/make_screenshots.py

Everything shown comes from the demo adapters (invented streamers, channels and clips, placeholder
videos): never point this at real data. Needs the built web UI (`cd web && npm run build`), Playwright's
Chromium (`playwright install chromium`) and ffmpeg (for the GIF).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Page, ViewportSize, sync_playwright

ROOT = Path(__file__).resolve().parents[2]  # <repo>/python/scripts/x.py -> <repo>
OUT = ROOT / "docs" / "images"
SIZE: ViewportSize = {"width": 1280, "height": 800}
PORT_APP, PORT_NEW = 8190, 8191


@contextmanager
def demo_server(port: int, *flags: str) -> Iterator[str]:
    command = [sys.executable, "-m", "vicecut", "serve", "--demo", "--port", str(port), *flags]
    process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(f"{base}/api/v1/healthz", timeout=2)  # noqa: S310
                break
            except OSError:
                time.sleep(1)
        else:
            raise SystemExit(f"the demo server on port {port} did not start")
        yield base
    finally:
        process.terminate()
        process.wait(timeout=15)


def shot(page: Page, name: str) -> None:
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(400)  # let fonts and images settle
    page.screenshot(path=str(OUT / f"{name}.png"))
    print("wrote", f"docs/images/{name}.png")


def app_screens(base: str) -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport=SIZE)
        for path, name in (
            ("/", "dashboard"),
            ("/discover", "discover"),
            ("/clips", "clips"),
        ):
            page.goto(base + path)
            shot(page, name)
        page.goto(base + "/clips")
        page.get_by_role("link", name="AI score").first.click()
        page.get_by_role("button", name="Approve clip").wait_for()
        settle_player(page)
        shot(page, "clip-review")
        page.goto(base + "/settings/ai")
        shot(page, "settings")
        page.goto(base + "/settings/storage")
        page.get_by_role("button", name="Clean up now").wait_for()
        shot(page, "storage")
        publishing_screen(page, base)
        jobs_screen(page, base)
        browser.close()


def publishing_screen(page: Page, base: str) -> None:
    """The Publishing page with a post in it (a demo clip approved first)."""
    page.goto(base + "/clips")
    page.get_by_role("link", name="AI score").last.click()
    page.get_by_role("button", name="Approve clip").click()
    page.get_by_text("Approved.").wait_for()
    page.goto(base + "/queue")
    page.get_by_role("button", name="Pause posting").wait_for()
    shot(page, "publishing")


def jobs_screen(page: Page, base: str) -> None:
    """A demo scan caught while it renders: stages, moments and the log."""
    page.goto(base + "/jobs")
    page.get_by_role("button", name="Scan a video").first.click()
    page.get_by_label("YouTube link").fill("https://www.youtube.com/watch?v=demo1234567")
    page.get_by_role("button", name="Start scan").click()
    page.get_by_text("Scan started.").wait_for()
    page.keyboard.press("Escape")
    page.get_by_text("of video").first.wait_for(timeout=30_000)  # the rendering stage
    page.wait_for_timeout(400)
    page.screenshot(path=str(OUT / "jobs.png"))
    print("wrote docs/images/jobs.png")


def wizard_screens(base: str) -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport=SIZE)
        page.goto(base)
        page.get_by_role("button", name="Get started").click()
        page.get_by_text("ffmpeg was not found").wait_for()
        shot(page, "wizard-system")
        page.get_by_role("button", name="Check again").click()
        page.get_by_text("ffmpeg version 7.1 (demo)").wait_for()
        page.get_by_role("button", name="Continue", exact=True).click()
        page.get_by_text("This computer:").wait_for()
        shot(page, "wizard-models")
        browser.close()


def shell_screens(base: str) -> None:
    """The command palette, the shortcut list and the clip library as a table."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport=SIZE)
        page.goto(base + "/clips?view=table")
        shot(page, "clips-table")
        page.keyboard.press("Control+k")
        page.get_by_role("combobox").fill("https://www.youtube.com/watch?v=demoGTA6vid")
        page.get_by_role("option", name="Scan this video").wait_for()
        shot(page, "palette")
        page.keyboard.press("Escape")
        page.get_by_role("dialog").wait_for(state="hidden")
        page.keyboard.press("Shift+?")
        page.get_by_role("dialog", name="Keyboard shortcuts").wait_for()
        shot(page, "shortcuts")
        browser.close()


def light_screens(base: str) -> None:
    """The light theme, picked in the theme menu (Studio opens dark)."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport=SIZE)
        page.add_init_script("localStorage.setItem('vicecut.appearance', 'light')")
        page.goto(base + "/")
        shot(page, "dashboard-light")
        page.goto(base + "/clips")
        page.get_by_role("link", name="AI score").first.click()
        page.get_by_role("button", name="Approve clip").wait_for()
        settle_player(page)
        shot(page, "clip-review-light")
        browser.close()


def phone_screens(base: str) -> None:
    """Two phone screens side by side: the dashboard with More open, and a clip under review."""
    ffmpeg = shutil.which("ffmpeg")
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        page.goto(base + "/clips")
        page.get_by_role("link", name="AI score").first.click()
        page.get_by_role("button", name="Approve clip").wait_for()
        settle_player(page)
        page.screenshot(path=f"{tmp}/clip.png")
        page.goto(base + "/")
        page.wait_for_load_state("networkidle")
        page.get_by_role("button", name="More").click()
        page.get_by_role("menuitem", name="Settings").wait_for()
        page.screenshot(path=f"{tmp}/home.png")
        browser.close()
        if ffmpeg is None:
            print("ffmpeg not found: skipping phone.png")
            return
        side_by_side = (
            "[0]pad=iw+48:ih:0:0:color=0x111110[a];[a][1]hstack,scale=iw/2:-1:flags=lanczos"
        )
        subprocess.run(
            [ffmpeg, "-y", "-loglevel", "error", "-i", f"{tmp}/home.png", "-i", f"{tmp}/clip.png",
             "-filter_complex", side_by_side, str(OUT / "phone.png")],
            check=True,
        )  # fmt: skip
        print("wrote docs/images/phone.png")


def settle_player(page: Page) -> None:
    """The player shows a spinner until it has data: seek into the clip and let it fade."""
    page.evaluate(
        """() => new Promise((done) => {
            const video = document.querySelector('video');
            video.addEventListener('seeked', () => done(), { once: true });
            video.currentTime = 1.5;
        })"""
    )
    page.wait_for_timeout(2000)


def keyboard_gif(base: str) -> None:
    """Studio from the keyboard: the palette, the table, a clip, J/K/L, N, A and the shortcut list."""

    def act(page: Page) -> None:
        page.goto(base + "/")
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(900)
        page.keyboard.press("Control+k")
        page.get_by_role("combobox").press_sequentially("clips", delay=120)
        page.wait_for_timeout(500)
        page.keyboard.press("Enter")
        page.get_by_role("radio", name="Table").click()
        page.wait_for_timeout(1000)
        page.get_by_role("table", name="Clips").get_by_role("rowheader").first.get_by_role(
            "link"
        ).click()
        page.get_by_role("button", name="Approve clip").wait_for()
        page.wait_for_timeout(900)
        for key in ("k", "l", "l", "j"):
            page.keyboard.press(key)
            page.wait_for_timeout(500)
        page.keyboard.press("n")
        page.get_by_role("button", name="Approve clip").wait_for()
        page.wait_for_timeout(900)
        page.keyboard.press("a")
        page.get_by_text("Approved.").wait_for()
        page.wait_for_timeout(1000)
        page.keyboard.press("Shift+?")
        page.wait_for_timeout(1600)

    record_gif(act, "keyboard.gif")


def review_gif(base: str) -> None:
    """Reviewing a clip: open it, read the post as it will go out, edit it, approve, next clip."""

    def act(page: Page) -> None:
        page.goto(base + "/clips")
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(900)
        page.get_by_role("link", name="AI score").first.click()
        page.get_by_text("Will be posted as").wait_for()
        page.wait_for_timeout(1400)
        page.get_by_role("button", name="Edit").click()
        page.get_by_label("Caption").fill("Pha tự sát để đời =))) #gaming #vn")
        page.wait_for_timeout(900)
        page.get_by_role("button", name="Save").click()
        page.wait_for_timeout(1200)
        page.get_by_role("button", name="Approve clip").click()
        page.wait_for_timeout(1300)
        page.get_by_role("link", name="Next clip").click()
        page.get_by_role("button", name="Approve clip").wait_for()
        page.wait_for_timeout(1200)

    record_gif(act, "review.gif")


def scan_gif(base: str) -> None:
    """A scan from a YouTube link, followed stage by stage on the Jobs page."""

    def act(page: Page) -> None:
        page.goto(base + "/jobs")
        page.wait_for_load_state("networkidle")
        page.get_by_role("button", name="Scan a video").first.click()
        page.get_by_label("YouTube link").fill("https://www.youtube.com/watch?v=demoGTA6vid")
        page.wait_for_timeout(700)
        page.get_by_role("button", name="Start scan").click()
        page.get_by_text("Scan started.").wait_for()
        page.wait_for_timeout(700)
        page.keyboard.press("Escape")
        page.get_by_text("of video").first.wait_for(timeout=30_000)  # the rendering stage
        page.wait_for_timeout(2500)

    record_gif(act, "scan.gif")


def record_gif(act: Callable[[Page], None], name: str) -> None:
    """Records ``act`` in a browser and turns the video into a small looping GIF."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        print(f"ffmpeg not found: skipping {name}")
        return
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(
            viewport={"width": 1100, "height": 700},
            record_video_dir=tmp,
            record_video_size={"width": 1100, "height": 700},
        )
        page = context.new_page()
        act(page)
        video = Path(page.video.path()) if page.video else None
        context.close()
        browser.close()
        if video is None:
            return
        target = OUT / name
        filters = "fps=8,scale=800:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer"
        subprocess.run(
            [ffmpeg, "-y", "-loglevel", "error", "-i", str(video), "-vf", filters, str(target)],
            check=True,
        )
        print(f"wrote docs/images/{name}", f"({target.stat().st_size / 1e6:.1f} MB)")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with demo_server(PORT_APP) as base:
        shell_screens(base)
        light_screens(base)
        phone_screens(base)
        keyboard_gif(base)  # approves a clip: before the screens that show the review queue
    with demo_server(PORT_APP) as base:
        app_screens(base)
        review_gif(base)
        scan_gif(base)
    with demo_server(PORT_NEW, "--first-run") as base:
        wizard_screens(base)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
