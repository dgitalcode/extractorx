"""Saves chosen images under clear names, converted and resized if asked."""

from __future__ import annotations

import logging
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator, Sequence, Tuple

from core.extractor import ExtractedImage
from core.image_utils import convert_image
from utils.path_utils import ensure_directory, sanitize_filename, unique_path

#: Choice shown in the interface -> (Pillow format, extension).
EXPORT_FORMATS = {
    "original": ("", ""), "webp": ("WEBP", ".webp"),
    "jpg": ("JPEG", ".jpg"), "png": ("PNG", ".png"),
}


@dataclass
class ExportResult:
    """What was written, and how much space it takes compared with before."""

    target: Path
    count: int = 0
    failed: int = 0
    bytes_before: int = 0
    bytes_after: int = 0


def export_name(image: ExtractedImage, number: int, extension: str) -> str:
    """``Spring_Catalog-page-12-003.webp``: document, place, number."""
    stem = sanitize_filename(Path(image.source_document).stem).replace(" ", "_")
    place = re.match(r"(\w+) (\d+)", image.where)
    middle = f"-{place[1].lower()}-{place[2]}" if place else ""
    return f"{stem}{middle}-{number:03d}{extension}"


def export_images(
    images: Sequence[ExtractedImage],
    folder: Path,
    logger: logging.Logger,
    image_format: str = "original",
    max_side: int = 0,
    as_zip: bool = False,
    on_progress: Callable[[int], None] = lambda _done: None,
) -> ExportResult:
    """Write ``images`` into ``folder``, or into one ZIP file inside it."""
    ensure_directory(folder)
    if as_zip:
        result = ExportResult(unique_path(folder / "ExtractorX_images.zip"))
        with zipfile.ZipFile(result.target, "w", zipfile.ZIP_STORED) as archive:
            for name, data in _render(images, image_format, max_side, logger,
                                      result, on_progress):
                archive.writestr(name, data)
    else:
        result = ExportResult(folder)
        for name, data in _render(images, image_format, max_side, logger,
                                  result, on_progress):
            unique_path(folder / name).write_bytes(data)
    logger.info("Exported %d image(s) to %s", result.count, result.target)
    return result


def _render(
    images: Sequence[ExtractedImage], image_format: str, max_side: int,
    logger: logging.Logger, result: ExportResult, on_progress: Callable[[int], None],
) -> Iterator[Tuple[str, bytes]]:
    pil_format, extension = EXPORT_FORMATS[image_format]
    for number, image in enumerate(images, start=1):
        source = image.saved_path
        try:
            if source is None:
                raise ValueError("the file was not saved")
            data, suffix = source.read_bytes(), source.suffix
            before = len(data)
            is_drawing = suffix == ".svg"  # stays sharp at any size: copy as it is
            if not is_drawing and (pil_format or _too_big(image, max_side)):
                target = pil_format or {".jpg": "JPEG", ".webp": "WEBP"}.get(suffix, "PNG")
                data = convert_image(data, target, max_side)
                suffix = extension or {"JPEG": ".jpg", "WEBP": ".webp"}.get(target, ".png")
        except (OSError, ValueError) as exc:
            logger.warning("Not exported: %s (%s)", source, exc)
            result.failed += 1
        else:
            result.count += 1
            result.bytes_before += before
            result.bytes_after += len(data)
            yield export_name(image, number, suffix), data
        on_progress(number)


def _too_big(image: ExtractedImage, max_side: int) -> bool:
    return bool(max_side) and max(image.width, image.height) > max_side
