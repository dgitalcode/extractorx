"""Reads the words inside a picture with the recognizer built into Windows.

Nothing is downloaded and nothing leaves the computer. Where the recognizer is
missing, ``available()`` is False and the rest of the application still works.
"""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import List

from PIL import Image, ImageOps

try:
    from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter
except ImportError:  # not Windows, or the packages are not installed
    OcrEngine = None

_LONGEST, _SHORTEST = 2600, 40
_LETTERS = str.maketrans({"ة": "ه", "ى": "ي", "ـ": ""})


def fold(text: str) -> str:
    """Lower case without accents or vowel marks, so "facture payee" finds "Payée"."""
    plain = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in plain if not unicodedata.combining(c)).translate(_LETTERS)


def available() -> bool:
    try:
        return OcrEngine is not None and bool(OcrEngine.available_recognizer_languages)
    except OSError:
        return False


def _is_arabic(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return sum("\u0600" <= c <= "\u06ff" for c in letters) * 2 > len(letters)


def read_text(picture: Path) -> str:
    """The words in ``picture``, one line of text per line; "" when there are none."""
    if not available():
        return ""
    with Image.open(picture) as opened:
        img = ImageOps.exif_transpose(opened).convert("RGBA")
    if min(img.size) < _SHORTEST:
        return ""
    if max(img.size) > _LONGEST:
        img.thumbnail((_LONGEST, _LONGEST), Image.Resampling.LANCZOS)
    elif max(img.size) < 800:  # small print is read better enlarged
        img = img.resize((img.width * 2, img.height * 2), Image.Resampling.LANCZOS)
    if min(img.size) < _SHORTEST:
        return ""
    flat = Image.new("RGBA", img.size, "white")
    flat.alpha_composite(img)
    writer = DataWriter()
    writer.write_bytes(flat.tobytes("raw", "BGRA"))
    bitmap = SoftwareBitmap.create_copy_from_buffer(
        writer.detach_buffer(), BitmapPixelFormat.BGRA8, flat.width, flat.height)

    # One recognizer per script is enough: they differ in the alphabet they know.
    best: dict[str, str] = {}
    for language in OcrEngine.available_recognizer_languages:
        engine = OcrEngine.try_create_from_language(language)
        if engine is None:
            continue
        right_to_left = language.language_tag[:2] in ("ar", "he", "fa", "ur")
        lines: List[str] = []
        for line in engine.recognize_async(bitmap).get().lines:
            words = [w.text for w in line.words]
            # The recognizer lists words from left to right on the page.
            lines.append(" ".join(words[::-1] if right_to_left and _is_arabic(line.text)
                                  else words))
        best[language.language_tag] = "\n".join(lines)
    for tag, text in best.items():
        if tag.startswith("ar") and text and _is_arabic(text):
            return text
    others = [t for tag, t in best.items() if not tag.startswith("ar")]
    return max(others or best.values(), key=lambda t: sum(c.isalpha() for c in t), default="")
