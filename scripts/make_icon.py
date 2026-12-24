"""Draws the application icon: a film strip with one frame picked out."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ICONS = Path(__file__).resolve().parent.parent / "resources" / "icons"
FILM, EDGE, LIGHT = "#0f1314", "#ffc91f", "#ffffff"


def draw(size: int = 1024) -> Image.Image:
    u = size / 64
    icon = Image.new("RGBA", (size, size))
    pen = ImageDraw.Draw(icon)
    pen.rounded_rectangle((3 * u, 3 * u, 51 * u, 61 * u), 8 * u, FILM)
    for row in range(4):
        y = (9.5 + row * 12.7) * u
        pen.rounded_rectangle((8 * u, y, 15 * u, y + 7 * u), 1.6 * u, LIGHT)
    frame = Image.new("RGBA", (size, size))
    ImageDraw.Draw(frame).rounded_rectangle((22 * u, 15 * u, 60 * u, 49 * u), 4 * u, EDGE)
    frame = frame.rotate(-8, Image.Resampling.BICUBIC, center=(41 * u, 32 * u))
    icon.alpha_composite(frame)
    return icon


if __name__ == "__main__":
    art = draw()
    art.resize((512, 512), Image.Resampling.LANCZOS).save(ICONS / "extractorx.png")
    art.resize((256, 256), Image.Resampling.LANCZOS).save(
        ICONS / "extractorx.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
