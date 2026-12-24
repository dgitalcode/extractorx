"""Extraction engine: one extractor per document family.

Each document gets its own output folder. Format subfolders appear only when
an image of that format exists. Every image remembers where it came from.
"""

from __future__ import annotations

import email
import email.policy
import logging
import posixpath
import re
import time
import zipfile
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, ClassVar, Dict, Iterator, List, Optional, Tuple, Type

import config
from core.file_handler import FileHandler
from core.image_utils import convert_image, detect_image_format, is_svg
from utils.hash_utils import DuplicateDetector
from utils.path_utils import ensure_directory, sanitize_filename, unique_path

#: Largest single media part read from an archive (guards against zip bombs).
_MAX_PART_BYTES = 300 * 1024 * 1024

class PasswordNeeded(ValueError):
    """The document opens only with a password (none, or a wrong one, was given)."""


_PNG_END = b"IEND\xaeB`\x82"


@dataclass(frozen=True)
class Payload:
    """Raw image bytes and the place they were found ("Page 4", "Slide 2")."""

    data: bytes
    where: str = ""


# ================================================================== models

#: Duplicate handling modes: route to DUPLICATES/, skip saving, or keep inline.
DUPLICATE_MODES: Tuple[str, ...] = ("separate", "skip", "keep")


@dataclass(frozen=True)
class ExtractedImage:
    """A single image extracted from a document.

    ``saved_path`` is None when the image was a duplicate and the
    duplicate handling mode is ``"skip"``.
    """

    saved_path: Optional[Path]
    format_folder: str
    size_bytes: int
    sha256: str
    is_duplicate: bool
    source_document: str
    width: int = 0
    height: int = 0
    where: str = ""


ProgressCallback = Callable[[ExtractedImage], None]
StopCheck = Callable[[], bool]


@dataclass
class ExtractionResult:
    """Outcome of extracting a single document."""

    source: Path
    success: bool = False
    images: List[ExtractedImage] = field(default_factory=list)
    error: Optional[str] = None
    duration_seconds: float = 0.0
    output_folder: Optional[Path] = None
    #: Pictures found but not readable (reported, never hidden).
    skipped: int = 0
    cancelled: bool = False
    #: The document needs a password, or the one given is wrong.
    locked: bool = False

    @property
    def total_images(self) -> int:
        return len(self.images)

    @property
    def duplicate_count(self) -> int:
        return sum(1 for img in self.images if img.is_duplicate)

    @property
    def format_breakdown(self) -> Dict[str, int]:
        """Per-format count of unique images found in this document."""
        breakdown: Dict[str, int] = {}
        for image in self.images:
            if not image.is_duplicate:
                breakdown[image.format_folder] = (
                    breakdown.get(image.format_folder, 0) + 1
                )
        return breakdown


@dataclass
class ExtractionSummary:
    """Aggregated statistics over one or more extraction results."""

    results: List[ExtractionResult] = field(default_factory=list)
    started_at: datetime = field(default_factory=datetime.now)
    output_dir: Optional[Path] = None

    def add(self, result: ExtractionResult) -> None:
        self.results.append(result)

    @property
    def files_processed(self) -> int:
        return sum(1 for r in self.results if r.success)

    @property
    def files_failed(self) -> int:
        return sum(1 for r in self.results if not r.success)

    @property
    def total_images(self) -> int:
        return sum(r.total_images for r in self.results)

    @property
    def duplicate_count(self) -> int:
        return sum(r.duplicate_count for r in self.results)

    @property
    def skipped_count(self) -> int:
        return sum(r.skipped for r in self.results)

    @property
    def total_size_bytes(self) -> int:
        return sum(img.size_bytes for r in self.results for img in r.images)

    @property
    def processing_time_seconds(self) -> float:
        return sum(r.duration_seconds for r in self.results)

    @property
    def format_breakdown(self) -> Dict[str, int]:
        breakdown: Dict[str, int] = {}
        for result in self.results:
            for fmt, count in result.format_breakdown.items():
                breakdown[fmt] = breakdown.get(fmt, 0) + count
        return breakdown


# ============================================================== extractors

class BaseExtractor(ABC):
    """Common extraction pipeline for all document types.

    Subclasses only implement :meth:`_read_payloads`, which yields the
    images of their file format as :class:`Payload` objects.
    """

    #: File extensions handled by the extractor (lowercase, with dot).
    extensions: ClassVar[Tuple[str, ...]] = ()

    def __init__(
        self,
        output_root: Path,
        logger: logging.Logger,
        duplicate_detector: Optional[DuplicateDetector] = None,
        duplicate_mode: str = "separate",
        password: str = "",
    ) -> None:
        if duplicate_mode not in DUPLICATE_MODES:
            raise ValueError(f"Invalid duplicate mode: {duplicate_mode}")
        self._output_root = Path(output_root)
        self._logger = logger
        self._files = FileHandler(logger)
        self._duplicates = duplicate_detector or DuplicateDetector(
            config.HASH_ALGORITHM
        )
        self._duplicate_mode = duplicate_mode
        self._password = password

    # ------------------------------------------------------------- public

    def extract(
        self,
        document: Path,
        progress_callback: Optional[ProgressCallback] = None,
        should_stop: StopCheck = lambda: False,
    ) -> ExtractionResult:
        """Extract all images from ``document`` into its own subfolder.

        Returns:
            An :class:`ExtractionResult`; failures are captured in
            ``result.error`` rather than raised.
        """
        document = Path(document)
        result = ExtractionResult(source=document)
        start = time.perf_counter()

        try:
            if document.suffix.lower() not in self.extensions:
                raise ValueError(
                    f"{type(self).__name__} cannot handle '{document.suffix}'"
                )
            if not document.is_file():
                raise ValueError(f"File not found: {document}")

            # Dedicated folder per source file (collision-safe).
            doc_folder = unique_path(
                self._output_root / sanitize_filename(document.stem)
            )
            for payload in self._read_payloads(document):
                if should_stop():
                    result.cancelled = True
                    break
                image = self._store_image(
                    payload, doc_folder, document.name,
                    index=len(result.images) + 1,
                )
                if image is None:
                    result.skipped += 1
                    continue
                result.images.append(image)
                if progress_callback:
                    progress_callback(image)

            if doc_folder.is_dir():
                result.output_folder = doc_folder
            result.success = True
            self._logger.info(
                "Extracted %d image(s) (%d duplicate(s), %d unreadable) from %s",
                result.total_images, result.duplicate_count, result.skipped,
                document.name,
            )
        except Exception as exc:
            result.error = str(exc)
            result.locked = isinstance(exc, PasswordNeeded)
            self._logger.error("Extraction failed for %s: %s", document, exc)
        finally:
            result.duration_seconds = time.perf_counter() - start

        return result

    # ----------------------------------------------------------- abstract

    @abstractmethod
    def _read_payloads(self, document: Path) -> Iterator[Payload]:
        """Yield every image embedded in ``document``."""

    # ------------------------------------------------------------ shared

    def _read_archive_media(
        self, document: Path, is_media: Callable[[str], bool],
        where: Callable[[zipfile.ZipFile], Dict[str, str]] = lambda _: {},
    ) -> Iterator[Payload]:
        """Read the picture parts of a ZIP based document (OOXML, ODF, EPUB)."""
        if not zipfile.is_zipfile(document):
            raise ValueError(
                f"{document.name} is damaged, password-protected or not a real "
                f"{document.suffix} file"
            )
        with zipfile.ZipFile(document) as archive:
            places = where(archive)
            entries = [i for i in archive.infolist()
                       if not i.is_dir() and is_media(i.filename)]
            order = {name: n for n, name in enumerate(places)}
            entries.sort(key=lambda i: (order.get(i.filename, len(order)),
                                        _natural(i.filename)))
            for entry in entries:
                if entry.file_size > _MAX_PART_BYTES:
                    self._logger.warning("Too large, skipped: %s", entry.filename)
                    data = b""
                else:
                    try:
                        data = archive.read(entry)
                    except (zipfile.BadZipFile, OSError, RuntimeError) as exc:
                        self._logger.warning("Unreadable %s: %s", entry.filename, exc)
                        data = b""
                yield Payload(data, places.get(entry.filename, ""))

    def _carve_legacy_payloads(self, document: Path) -> Iterator[Payload]:
        """Find images inside a legacy binary file (.doc/.ppt) by signature."""
        blob = document.read_bytes()
        if not blob.startswith(b"\xd0\xcf\x11\xe0"):
            raise ValueError(f"{document.name} is not a real {document.suffix} file")
        position = 0
        starts = re.compile(rb"\xff\xd8\xff|\x89PNG\r\n\x1a\n|GIF8[79]a")
        while (found := starts.search(blob, position)) is not None:
            start = found.start()
            end = _image_end(blob, start)
            if end and detect_image_format(blob[start:end]) is not None:
                yield Payload(blob[start:end])
                position = end
            else:
                position = start + 3

    def _store_image(
        self, payload: Payload, doc_folder: Path, source_name: str, index: int
    ) -> Optional[ExtractedImage]:
        """Classify, deduplicate and persist one image payload.

        Format folders are created lazily by ``save_bytes`` - only formats
        that actually occur produce a folder.
        """
        data = payload.data
        info = detect_image_format(data)
        if info is None and data and not is_svg(data):
            # JPEG 2000, WMF/EMF (on Windows) and other formats Pillow can read.
            try:
                data = convert_image(data, "PNG")
                info = detect_image_format(data)
            except ValueError:
                pass
        if info is None:
            self._logger.warning(
                "Unreadable picture (%d bytes) in %s", len(data), source_name
            )
            return None

        digest, is_duplicate = self._duplicates.register(data)

        saved_path: Optional[Path] = None
        if is_duplicate and self._duplicate_mode == "skip":
            self._logger.debug("Skipped duplicate image from %s", source_name)
        else:
            if is_duplicate and self._duplicate_mode == "separate":
                folder = config.DUPLICATES_FOLDER
            else:
                folder = info.folder
            filename = f"image_{index:04d}{info.extension}"
            try:
                saved_path = self._files.save_bytes(
                    doc_folder / folder / filename, data
                )
            except OSError as exc:
                self._logger.error("Failed to save %s: %s", filename, exc)
                return None
            self._logger.debug(
                "Saved %s -> %s/%s (%s)", filename, doc_folder.name, folder,
                "duplicate" if is_duplicate else "unique",
            )

        return ExtractedImage(
            saved_path=saved_path,
            format_folder=info.folder,
            size_bytes=len(data),
            sha256=digest,
            is_duplicate=is_duplicate,
            source_document=source_name,
            width=info.width,
            height=info.height,
            where=payload.where,
        )


# ---------------------------------------------------------------- helpers

def _natural(name: str) -> List[object]:
    """Sort key that puts image2 before image10."""
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", name)]


def _image_end(blob: bytes, start: int) -> Optional[int]:
    """End offset of the image that begins at ``start``, or None."""
    if blob.startswith(b"\x89PNG", start):
        end = blob.find(_PNG_END, start)
        return end + len(_PNG_END) if end != -1 else None
    if blob.startswith(b"GIF", start):
        end = blob.find(b"\x00;", start)
        while end != -1:
            if detect_image_format(blob[start:end + 2], full=True) is not None:
                return end + 2
            end = blob.find(b"\x00;", end + 1)
            if end - start > 20_000_000:
                break
        return None
    # JPEG: walk the segments, so an embedded thumbnail does not end the image.
    position = start + 2
    while position + 4 <= len(blob) and blob[position] == 0xFF:
        marker = blob[position + 1]
        length = int.from_bytes(blob[position + 2:position + 4], "big")
        position += 2 + length
        if marker == 0xDA:  # compressed data follows until the end marker
            while (end := blob.find(b"\xff", position)) != -1 and end + 1 < len(blob):
                following = blob[end + 1]
                if following == 0xD9:
                    return end + 2
                if following == 0 or 0xD0 <= following <= 0xD7 or following == 0xFF:
                    position = end + (1 if following == 0xFF else 2)
                    continue
                position = end  # another segment (progressive JPEG)
                break
            else:
                return None
    return None


def _relation_places(
    archive: zipfile.ZipFile, folder: str, stem: str, label: str
) -> Dict[str, str]:
    """Map media parts to the slides (or sheets) that show them."""
    names = set(archive.namelist())
    pattern = re.compile(rf"{folder}/{stem}(\d+)\.xml$")
    pages = sorted((int(m[1]), n) for n in names if (m := pattern.match(n)))
    places: Dict[str, List[int]] = {}
    for number, name in pages:
        rels = f"{folder}/_rels/{posixpath.basename(name)}.rels"
        if rels not in names:
            continue
        text = archive.read(rels).decode("utf-8", "ignore")
        for target in re.findall(r'Target="([^"]+)"', text):
            part = posixpath.normpath(
                target.lstrip("/") if target.startswith("/")
                else posixpath.join(folder, target)
            )
            if part in names and number not in places.setdefault(part, []):
                places[part].append(number)
    return {part: _numbered(label, found) for part, found in places.items()}


def _numbered(label: str, numbers: List[int]) -> str:
    """"Page 3", or "Page 3, 8, 12 +4" when an image is used often."""
    text = ", ".join(str(n) for n in numbers[:3])
    more = f" +{len(numbers) - 3}" if len(numbers) > 3 else ""
    return f"{label} {text}{more}"


class WordExtractor(BaseExtractor):
    """Microsoft Word."""

    extensions = (".docx", ".docm", ".dotx", ".doc")

    def _read_payloads(self, document: Path) -> Iterator[Payload]:
        if document.suffix.lower() != ".doc":
            return self._read_archive_media(
                document, lambda n: n.startswith("word/media/"))
        return self._carve_legacy_payloads(document)


class PowerPointExtractor(BaseExtractor):
    """PowerPoint."""

    extensions = (".pptx", ".pptm", ".ppsx", ".potx", ".ppt", ".pps")

    def _read_payloads(self, document: Path) -> Iterator[Payload]:
        if document.suffix.lower() not in (".ppt", ".pps"):
            return self._read_archive_media(
                document, lambda n: n.startswith("ppt/media/"),
                lambda z: _relation_places(z, "ppt/slides", "slide", "Slide"))
        return self._carve_legacy_payloads(document)


class ArchiveExtractor(BaseExtractor):
    """Other ZIP based documents: Excel, OpenDocument, EPUB and comic books."""

    extensions = (".xlsx", ".xlsm", ".odt", ".odp", ".ods", ".odg", ".epub", ".cbz")

    def _read_payloads(self, document: Path) -> Iterator[Payload]:
        if document.suffix.lower() in (".xlsx", ".xlsm"):
            return self._read_archive_media(
                document, lambda n: n.startswith("xl/media/"))
        if document.suffix.lower() in (".epub", ".cbz"):
            endings = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg")
            return self._read_archive_media(
                document, lambda n: n.lower().endswith(endings)
                and not n.startswith("__MACOSX/"))
        return self._read_archive_media(
            document, lambda n: n.startswith("Pictures/"))


class EmailExtractor(BaseExtractor):
    """Saved e-mail messages (.eml): pictures in the text and attached ones."""

    extensions = (".eml",)

    def _read_payloads(self, document: Path) -> Iterator[Payload]:
        with document.open("rb") as file:
            message = email.message_from_binary_file(file, policy=email.policy.default)
        if not message.keys():
            raise ValueError(f"{document.name} is not an e-mail message")
        for part in message.walk():
            if part.get_content_maintype() == "image":
                yield Payload(part.get_payload(decode=True) or b"")


class PDFExtractor(BaseExtractor):
    """PDF documents, through PyMuPDF."""

    extensions = (".pdf",)

    def _read_payloads(self, document: Path) -> Iterator[Payload]:
        import fitz  # PyMuPDF

        try:
            pdf = fitz.open(document)
        except Exception as exc:
            raise ValueError(f"{document.name} is damaged or not a PDF") from exc
        with pdf:
            if pdf.needs_pass and not pdf.authenticate(self._password):
                raise PasswordNeeded(f"{document.name} is password-protected")
            pages: Dict[int, List[int]] = {}
            masks: Dict[int, int] = {}
            for number in range(pdf.page_count):
                for info in pdf.get_page_images(number, full=True):
                    found = pages.setdefault(info[0], [])
                    if number + 1 not in found:
                        found.append(number + 1)
                    masks[info[0]] = info[1]
            # A soft mask is the transparency of another image, not a picture.
            mask_ids = set(masks.values()) - {0}
            for xref, found in pages.items():
                if xref not in mask_ids:
                    yield Payload(self._read_image(fitz, pdf, xref, masks[xref]),
                                  _numbered("Page", found))

    def _read_image(self, fitz, pdf, xref: int, mask: int) -> bytes:
        """Image bytes as stored, or a PNG when transparency must be rebuilt."""
        try:
            if mask:
                base, alpha = fitz.Pixmap(pdf, xref), fitz.Pixmap(pdf, mask)
                if base.alpha:
                    base = fitz.Pixmap(base, 0)
                if base.colorspace is None or base.colorspace.n > 3:
                    base = fitz.Pixmap(fitz.csRGB, base)
                if (base.width, base.height) == (alpha.width, alpha.height):
                    return fitz.Pixmap(base, alpha).tobytes("png")
            return pdf.extract_image(xref).get("image", b"")
        except Exception as exc:
            self._logger.warning("Unreadable PDF image %d: %s", xref, exc)
            return b""


# ================================================================= factory

_EXTRACTOR_CLASSES: Tuple[Type[BaseExtractor], ...] = (
    WordExtractor,
    PowerPointExtractor,
    PDFExtractor,
    ArchiveExtractor,
    EmailExtractor,
)


def supported_extensions() -> Tuple[str, ...]:
    """All file extensions handled by the registered extractors."""
    return tuple(
        ext for cls in _EXTRACTOR_CLASSES for ext in cls.extensions
    )


def create_extractor(
    document: Path,
    output_root: Path,
    logger: logging.Logger,
    duplicate_detector: Optional[DuplicateDetector] = None,
    duplicate_mode: str = "separate",
    password: str = "",
) -> BaseExtractor:
    """Instantiate the extractor matching ``document``'s file type.

    Raises:
        ValueError: When no registered extractor supports the extension.
    """
    suffix = Path(document).suffix.lower()
    for extractor_class in _EXTRACTOR_CLASSES:
        if suffix in extractor_class.extensions:
            return extractor_class(
                output_root, logger, duplicate_detector, duplicate_mode, password
            )
    raise ValueError(f"No extractor available for '{suffix}' files")
