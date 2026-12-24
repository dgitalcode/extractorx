"""Write sample documents from a folder of pictures (development tool).

    python scripts/create_demo_samples.py <pictures folder> [output folder]

Needs python-docx and python-pptx (see requirements-dev.txt).
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import fitz
from docx import Document
from docx.shared import Inches
from PIL import Image
from pptx import Presentation
from pptx.util import Inches as In

ROOT = Path(__file__).resolve().parent.parent


def shrunk(photo: Path, width: int) -> io.BytesIO:
    """A smaller, re-compressed copy, as people paste them into slides."""
    img = Image.open(photo).convert("RGB")
    img.thumbnail((width, width))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=62)
    out.seek(0)
    return out


def word(path: Path, title: str, photos: list[Path]) -> None:
    document = Document()
    document.add_heading(title, 1)
    for photo in photos:
        document.add_paragraph(photo.stem.split("_")[0].replace("-", " ").capitalize())
        document.add_picture(str(photo), width=Inches(3))
    document.save(path)


def slides(path: Path, title: str, photos: list, per_slide: int = 2) -> None:
    deck = Presentation()
    deck.slides.add_slide(deck.slide_layouts[0]).shapes.title.text = title
    for i in range(0, len(photos), per_slide):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        for j, photo in enumerate(photos[i:i + per_slide]):
            slide.shapes.add_picture(photo if isinstance(photo, io.BytesIO) else str(photo),
                                     In(0.5 + 4.7 * j), In(1), height=In(4.5))
    deck.save(path)


def pdf(path: Path, photos: list[Path]) -> None:
    with fitz.open() as book:
        for photo in photos:
            page = book.new_page()
            page.insert_image(fitz.Rect(72, 90, 523, 700), filename=str(photo))
        book.save(path)


def main(source: Path, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    photos = sorted(source.glob("*.jpg"))
    third = max(1, len(photos) // 3)
    first, second, last = photos[:third], photos[third:third * 2], photos[third * 2:]
    word(target / "Photos for the website.docx", "Photos for the website", first)
    pdf(target / "Spring catalog.pdf", second)
    slides(target / "Shop presentation.pptx", "Our shop",
           last + [shrunk(p, 420) for p in first[:4]])


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "samples")
