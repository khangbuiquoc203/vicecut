"""Make the logo files ViceCut uses from the one source picture (docs/brand/logo-source.png).

    uv run --with pillow --with numpy python scripts/make_brand_assets.py

Pillow and numpy are only needed here, so they are not dependencies of ViceCut. The source is a
sticker on solid black with a white outline: everything outside that outline becomes transparent
(the black ink inside the artwork stays), the grey rim of the outline becomes semi-transparent
white, then the picture is cropped to the sticker and written at the sizes below.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "brand" / "logo-source.png"
BRAND = ROOT / "docs" / "brand"
PUBLIC = ROOT / "web" / "public"
OUTLINE_ABOVE = 150  # brightness (0-255) of the sticker's white outline
SEAL = 6  # pixels the outline is thickened by to close its gaps (3 still leaks)
EMBLEM_BOTTOM = 0.62  # the sun, palm and hat end about here; the word mark starts below
INK = (16, 10, 26)  # the dark of the social card, a deep night purple


def transparent(source: Image.Image) -> Image.Image:
    rgb = np.asarray(source.convert("RGB")).astype(np.float32)
    light = rgb.max(axis=2)
    outside = _outside(light)
    band = _grow(outside, SEAL) & ~outside  # the dark, anti-aliased rim just outside the outline
    alpha = np.where(outside, 0.0, 255.0)
    alpha[band] = light[band]  # a grey rim pixel is the white outline, partly covering black
    out = rgb.copy()
    out[band] = 255
    image = Image.fromarray(np.dstack([out, alpha]).astype(np.uint8), "RGBA")
    return image.crop(image.getbbox())


def _outside(light: np.ndarray) -> np.ndarray:
    """Pixels outside the sticker. The white outline has hairline gaps, so it is thickened by
    ``SEAL`` pixels before the flood fill from the corners; the fill then stops short of it."""
    wall = _grow(light > OUTLINE_ABOVE, SEAL)
    # .copy(): an image made from a numpy array is read-only, and a flood fill on it does nothing
    mask = Image.fromarray(np.where(wall, 0, 255).astype(np.uint8)).copy()
    right, bottom = mask.width - 1, mask.height - 1
    for corner in ((0, 0), (right, 0), (0, bottom), (right, bottom)):
        if mask.getpixel(corner) == 255:
            ImageDraw.floodfill(mask, corner, 128)
    return np.asarray(mask) == 128


def _grow(mask: np.ndarray, pixels: int) -> np.ndarray:
    grown = ImageFilter.MaxFilter(2 * pixels + 1)
    return np.asarray(Image.fromarray(mask.astype(np.uint8) * 255).filter(grown)) > 0


def emblem(logo: Image.Image) -> Image.Image:
    """The picture without the word mark, squared: readable at favicon size."""
    top = logo.crop((0, 0, logo.width, int(logo.height * EMBLEM_BOTTOM)))
    top = top.crop(top.getbbox())
    side = max(top.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(top, ((side - top.width) // 2, (side - top.height) // 2), top)
    return square


def fit(image: Image.Image, width: int) -> Image.Image:
    height = round(image.height * width / image.width)
    return image.resize((width, height), Image.Resampling.LANCZOS)


def on_ink(image: Image.Image, size: int, margin: float) -> Image.Image:
    """An opaque square icon (Apple touch icon): the picture on the dark of the brand."""
    canvas = Image.new("RGBA", (size, size), (*INK, 255))
    inner = fit(image, round(size * (1 - 2 * margin)))
    canvas.paste(inner, ((size - inner.width) // 2, (size - inner.height) // 2), inner)
    return canvas


def social_card(logo: Image.Image) -> Image.Image:
    """1280x640, GitHub's social preview: the logo on a night gradient with the tagline."""
    width, height = 1280, 640
    y = np.linspace(0, 1, height)[:, None]
    top, bottom = np.array([34, 14, 52]), np.array(INK)
    gradient = (top + (bottom - top) * y[..., None]).repeat(width, axis=1).astype(np.uint8)
    card = Image.fromarray(gradient, "RGB").convert("RGBA")
    mark = fit(logo, 470)
    card.paste(mark, (90, (height - mark.height) // 2), mark)
    draw = ImageDraw.Draw(card)
    title, body = _font(64, bold=True), _font(32)
    draw.text((620, 210), "ViceCut", font=title, fill=(255, 255, 255))
    lines = ("GTA VI moments, found by AI,", "cut into 9:16 clips with", "Vietnamese subtitles.")
    for i, line in enumerate(lines):
        draw.text((620, 310 + i * 46), line, font=body, fill=(236, 214, 240))
    draw.text((620, 470), "Self-hosted · open source · MIT", font=_font(24), fill=(255, 170, 120))
    return card.convert("RGB")


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    names = ("segoeuib.ttf", "DejaVuSans-Bold.ttf") if bold else ("segoeui.ttf", "DejaVuSans.ttf")
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def main() -> int:
    logo = transparent(Image.open(SOURCE))
    mark = emblem(logo)
    outputs = {
        BRAND / "logo.png": fit(logo, 1024),
        BRAND / "logo-readme.png": fit(logo, 360),
        BRAND / "social-preview.png": social_card(logo),
        PUBLIC / "favicon-32.png": fit(mark, 32),
        PUBLIC / "icon-192.png": fit(mark, 192),
        PUBLIC / "icon-512.png": fit(mark, 512),
        PUBLIC / "apple-touch-icon.png": on_ink(mark, 180, 0.08),
        PUBLIC / "brand-mark.png": fit(mark, 96),
    }
    for path, image in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(path, optimize=True)
        print(f"wrote {path.relative_to(ROOT)} {image.size[0]}x{image.size[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
