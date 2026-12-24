"""
D-GITALCODE ExtractorX - Core package.
"""

from core.extractor import (
    BaseExtractor,
    ExtractionResult,
    ExtractionSummary,
    PDFExtractor,
    PowerPointExtractor,
    WordExtractor,
    create_extractor,
    supported_extensions,
)
from core.file_handler import FileHandler
from core.image_utils import ImageInfo, detect_image_format

__all__ = [
    "BaseExtractor",
    "ExtractionResult",
    "ExtractionSummary",
    "PDFExtractor",
    "PowerPointExtractor",
    "WordExtractor",
    "create_extractor",
    "supported_extensions",
    "FileHandler",
    "ImageInfo",
    "detect_image_format",
]
