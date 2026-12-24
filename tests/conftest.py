from __future__ import annotations

import io
import logging
import os
import random
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def picture(seed: int, size=(320, 240), mode="RGB") -> Image.Image:
    """A detailed picture that is different for every seed."""
    rng = random.Random(seed)
    colour = lambda: tuple(rng.randrange(256) for _ in range(3))
    img = Image.new("RGB", (640, 480), colour())
    draw = ImageDraw.Draw(img)
    for _ in range(25):
        x, y = rng.randrange(640), rng.randrange(480)
        draw.ellipse((x, y, x + rng.randrange(40, 220), y + rng.randrange(40, 220)), fill=colour())
    return img.resize(size).convert(mode)


def data(img: Image.Image, fmt="PNG", **options) -> bytes:
    buffer = io.BytesIO()
    img.save(buffer, fmt, **options)
    return buffer.getvalue()


@pytest.fixture
def log() -> logging.Logger:
    return logging.getLogger("test")
