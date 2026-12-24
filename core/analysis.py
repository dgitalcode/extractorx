"""What an image looks like: small preview, main colours and a visual fingerprint."""

from __future__ import annotations

import colorsys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image, ImageOps

PREVIEW_SIDE = 900
FAMILIES = ("red", "orange", "yellow", "green", "teal", "blue", "purple",
            "pink", "brown", "white", "grey", "black")
_NEUTRAL = {"brown", "white", "grey", "black"}

_GRID = 16
#: Of 256 fingerprint bits, how many may differ between two copies.
_MAX_BITS = 20
_MAX_TONE = 14


@dataclass(frozen=True)
class Look:
    """Visual description of one image."""

    preview: Path
    colours: Tuple[str, ...]
    families: Dict[str, float]
    fingerprint: int
    tone: Tuple[float, float, float]
    ratio: float
    contrast: float


def colour_family(r: int, g: int, b: int) -> str:
    """Name the colour family a person would use for this colour."""
    hue, light, sat = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    hue *= 360
    chroma = (max(r, g, b) - min(r, g, b)) / 255
    if light < 0.12:
        return "black"
    top = max(r, g, b, 1) / 255
    if chroma < 0.12 and chroma / top < 0.28:
        return "white" if light > 0.86 else "black" if light < 0.2 else "grey"
    if 12 <= hue < 48 and light < 0.42 or (hue < 50 and chroma < 0.32 and light < 0.6):
        return "brown"
    if hue < 14 or hue >= 345:
        return "pink" if light > 0.72 else "red"
    for limit, name in ((40, "orange"), (68, "yellow"), (160, "green"),
                        (195, "teal"), (255, "blue"), (295, "purple"), (345, "pink")):
        if hue < limit:
            return name
    return "red"


def has_family(look: "Look", family: str) -> bool:
    """True when a person would say the image contains this colour.

    Backgrounds are mostly neutral, so a vivid colour needs a smaller share.
    """
    share = look.families.get(family, 0)
    if family in _NEUTRAL:
        return share >= 0.3
    vivid = sum(v for name, v in look.families.items() if name not in _NEUTRAL)
    return share >= 0.045 and share >= vivid * 0.15


def describe(source: Path, preview_dir: Path, name: str) -> Optional[Look]:
    """Read ``source`` once, write its preview and describe it.

    Returns None for files Pillow cannot read (SVG drawings).
    """
    try:
        with Image.open(source) as opened:
            opened.draft("RGB", (PREVIEW_SIDE, PREVIEW_SIDE))
            opened.load()
            img = ImageOps.exif_transpose(opened)
            ratio = img.width / max(img.height, 1)
            has_alpha = "A" in img.getbands() or "transparency" in img.info
            img = img.convert("RGBA" if has_alpha else "RGB")
    except Exception:  # Pillow raises many types on damaged data
        return None
    img.thumbnail((PREVIEW_SIDE, PREVIEW_SIDE), Image.Resampling.LANCZOS)
    preview = preview_dir / f"{name}{'.png' if has_alpha else '.jpg'}"
    img.save(preview, **({} if has_alpha else {"quality": 90}))

    flat = img
    if has_alpha:
        flat = Image.new("RGB", img.size, "white")
        flat.paste(img, mask=img.getchannel("A"))

    small = flat.resize((72, 72), Image.Resampling.BOX)
    families: Dict[str, float] = {}
    for share, colour in _main_colours(small, 64):
        family = colour_family(*colour)
        families[family] = families.get(family, 0) + share
    colours = tuple("#%02x%02x%02x" % colour for _, colour in _main_colours(small, 6))

    grey = list(flat.convert("L").resize(
        (_GRID + 1, _GRID), Image.Resampling.BOX).get_flattened_data())
    bits = 0
    for y in range(_GRID):
        for x in range(_GRID):
            i = y * (_GRID + 1) + x
            bits = bits << 1 | (grey[i] > grey[i + 1])
    tone = small.resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))
    mean = sum(grey) / len(grey)
    contrast = (sum((v - mean) ** 2 for v in grey) / len(grey)) ** 0.5
    return Look(preview, colours, families, bits, tone, ratio, contrast)


def _main_colours(small: Image.Image, amount: int) -> List[Tuple[float, tuple]]:
    """(share, colour) pairs, the largest share first."""
    table = small.quantize(amount, method=Image.Quantize.MEDIANCUT)
    palette = table.getpalette() or []
    pixels = small.width * small.height
    return [(count / pixels, tuple(palette[i * 3:i * 3 + 3]))
            for count, i in sorted(table.getcolors(), reverse=True)]


def looks_same(a: Look, b: Look) -> bool:
    """True when two images are the same picture, resized or re-compressed.

    Nearly flat images carry too little detail for a safe answer.
    """
    if min(a.contrast, b.contrast) < 6 or abs(a.ratio / b.ratio - 1) > 0.03:
        return False
    if max(abs(x - y) for x, y in zip(a.tone, b.tone)) > _MAX_TONE:
        return False
    return (a.fingerprint ^ b.fingerprint).bit_count() <= _MAX_BITS
