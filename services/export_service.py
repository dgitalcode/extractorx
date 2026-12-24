"""Saves chosen images under clear names, converted and resized if asked.

This is the only place that writes pictures and reports for the user.
"""

from __future__ import annotations

import logging
import re
import tempfile
import zipfile
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Callable, Dict, List, Sequence

import config
from core.extractor import ExtractedImage, ExtractionResult, ExtractionSummary
from core.image_utils import convert_image, detect_image_format
from services.report_service import ReportService
from utils.hash_utils import compute_hash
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
    #: The files that were written, grouped by document.
    summary: ExtractionSummary = field(default_factory=ExtractionSummary)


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
    duplicate_mode: str = "keep",
    report_formats: Sequence[str] = (),
) -> ExportResult:
    """Write ``images`` and the reports into ``folder``, or into one ZIP file inside it.

    ``duplicate_mode`` is about files that are exactly the same within this export:
    "separate" (a DUPLICATES folder), "skip" or "keep".
    """
    ensure_directory(folder)
    if not as_zip:
        result = ExportResult(folder)
        _write(images, folder, image_format, max_side, logger, result, on_progress,
               duplicate_mode, report_formats)
    else:
        result = ExportResult(unique_path(folder / "ExtractorX_images.zip"))
        with tempfile.TemporaryDirectory(prefix="extractorx_zip_") as temporary:
            room = Path(temporary)
            _write(images, room, image_format, max_side, logger, result, on_progress,
                   duplicate_mode, report_formats)
            try:
                with zipfile.ZipFile(result.target, "w", zipfile.ZIP_STORED) as archive:
                    for file in sorted(f for f in room.rglob("*") if f.is_file()):
                        archive.write(file, file.relative_to(room))
            except OSError:  # for example a full disk: leave no broken ZIP behind
                result.target.unlink(missing_ok=True)
                raise
    result.summary.output_dir = result.target
    logger.info("Exported %d image(s) to %s", result.count, result.target)
    return result


def _write(
    images: Sequence[ExtractedImage], folder: Path, image_format: str, max_side: int,
    logger: logging.Logger, result: ExportResult, on_progress: Callable[[int], None],
    duplicate_mode: str, report_formats: Sequence[str],
) -> None:
    pil_format, extension = EXPORT_FORMATS[image_format]
    seen: set[str] = set()
    by_document: Dict[str, List[ExtractedImage]] = {}
    for number, image in enumerate(images, start=1):
        source, repeated = image.saved_path, image.sha256 in seen
        if repeated and duplicate_mode == "skip":
            on_progress(number)
            continue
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
            seen.add(image.sha256)
            place = folder
            if repeated and duplicate_mode == "separate":
                place = ensure_directory(folder / config.DUPLICATES_FOLDER)
            file = unique_path(place / export_name(image, number, suffix))
            file.write_bytes(data)
            result.count += 1
            result.bytes_before += before
            result.bytes_after += len(data)
            info = detect_image_format(data)
            by_document.setdefault(image.source_document, []).append(replace(
                image, saved_path=file, size_bytes=len(data), sha256=compute_hash(data),
                is_duplicate=repeated,
                format_folder=info.folder if info else image.format_folder,
                width=info.width if info else image.width,
                height=info.height if info else image.height))
        on_progress(number)
    result.summary.results = [
        ExtractionResult(Path(name), success=True, images=saved)
        for name, saved in by_document.items()]
    if result.count and report_formats:
        ReportService(logger).generate_all(result.summary, folder, report_formats)


def _too_big(image: ExtractedImage, max_side: int) -> bool:
    return bool(max_side) and max(image.width, image.height) > max_side
