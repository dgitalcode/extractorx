"""Image format detection and conversion, built on Pillow."""

from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Optional

from PIL import Image, ImageOps, UnidentifiedImageError

#: Mapping of PIL format identifiers to (extension, output folder name).
_PIL_FORMAT_MAP: dict[str, tuple[str, str]] = {
    "JPEG": (".jpg", "JPG"),
    "PNG": (".png", "PNG"),
    "GIF": (".gif", "GIF"),
    "BMP": (".bmp", "BMP"),
    "TIFF": (".tiff", "TIFF"),
    "WEBP": (".webp", "WEBP"),
}


@dataclass(frozen=True)
class ImageInfo:
    """Detected properties of an in-memory image."""

    extension: str
    folder: str
    width: int = 0
    height: int = 0


def is_svg(data: bytes) -> bool:
    """True for an SVG drawing."""
    head = data[:1024].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    return head.startswith((b"<?xml", b"<svg", b"<!doctype svg")) and b"<svg" in data[:4096].lower()


def detect_image_format(image_data: bytes, full: bool = False) -> Optional[ImageInfo]:
    """Format and size of raw image bytes, or None when not supported.

    ``full`` also decodes every pixel, which proves that the data is complete.
    """
    if is_svg(image_data):
        return ImageInfo(".svg", "SVG")
    try:
        with Image.open(io.BytesIO(image_data)) as img:
            mapped = _PIL_FORMAT_MAP.get(img.format or "")
            if mapped is None:
                return None
            if full:
                img.load()
            return ImageInfo(*mapped, img.width, img.height)
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError):
        return None


def convert_image(
    image_data: bytes, target_format: str, max_side: int = 0, quality: int = 86
) -> bytes:
    """Convert to PNG, JPEG or WEBP, optionally shrinking the longest side.

    Raises:
        ValueError: If the source cannot be decoded.
    """
    target = target_format.upper()
    try:
        with Image.open(io.BytesIO(image_data)) as img:
            img.load()
            img = ImageOps.exif_transpose(img)
            if target == "JPEG" and img.mode in ("RGBA", "LA", "PA", "P"):
                rgba = img.convert("RGBA")
                img = Image.new("RGB", rgba.size, "white")
                img.paste(rgba, mask=rgba.getchannel("A"))
            elif target == "JPEG" and img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            elif img.mode not in ("RGB", "RGBA", "L", "LA", "P", "1"):
                img = img.convert("RGB")
            if max_side and max(img.size) > max_side:
                if img.mode in ("P", "1"):
                    img = img.convert("RGBA")
                img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
            buffer = io.BytesIO()
            options = {"optimize": True} if target == "PNG" else {"quality": quality}
            img.save(buffer, format=target, **options)
            return buffer.getvalue()
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        raise ValueError(f"Cannot convert image: {exc}") from exc
