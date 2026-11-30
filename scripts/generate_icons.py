"""Generate favicon, apple-touch-icon, and PWA manifest icons from web/assets/logo.svg."""

from __future__ import annotations

import io
from pathlib import Path

import resvg_py
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
LOGO_SVG = ROOT / "web" / "assets" / "logo.svg"
ICONS_DIR = ROOT / "web" / "assets" / "icons"
CANVAS_BG = (249, 245, 237, 255)  # #F9F5ED Soft White Beige


def render_padded_icon(size: int, margin_ratio: float = 0.08) -> Image.Image:
    inner = max(1, int(round(size * (1.0 - 2.0 * margin_ratio))))
    png_bytes = resvg_py.svg_to_bytes(svg_path=str(LOGO_SVG), width=inner, height=inner)
    fg = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
    bg = Image.new("RGBA", (size, size), CANVAS_BG)
    offset = ((size - inner) // 2, (size - inner) // 2)
    bg.paste(fg, offset, fg)
    return bg


def main() -> None:
    if not LOGO_SVG.is_file():
        raise FileNotFoundError(f"Logo file not found: {LOGO_SVG}")
    ICONS_DIR.mkdir(parents=True, exist_ok=True)

    for filename, size in (
        ("favicon-32.png", 32),
        ("apple-touch-icon.png", 180),
        ("icon-192.png", 192),
        ("icon-512.png", 512),
    ):
        img = render_padded_icon(size)
        img.save(ICONS_DIR / filename, format="PNG")

    ico_32 = render_padded_icon(32)
    ico_32.save(ICONS_DIR / "favicon.ico", format="ICO", sizes=[(16, 16), (32, 32)])
    print(f"Generated icons in {ICONS_DIR}")


if __name__ == "__main__":
    main()
