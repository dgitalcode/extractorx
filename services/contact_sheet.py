"""A printable contact sheet: film strips on white paper.

Drawn with Qt, so Arabic and accented file names are shaped correctly.
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from PySide6.QtCore import QMarginsF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QImageReader,
    QPageLayout,
    QPageSize,
    QPainter,
    QPdfWriter,
    QPen,
)

import config
from core.extractor import ExtractedImage
from utils.format_utils import format_size

INK, EDGE, MARK, GREY = "#101415", "#ffc91f", "#e5352b", "#5b6669"
_COLUMNS, _ROWS = 4, 6
_DPI = 144
_LONGEST = 520  # preview pixels: sharp at print size, light to e-mail


def _font(family: str, points: float, weight: QFont.Weight) -> QFont:
    font = QFont(family, weight=weight)
    font.setPointSizeF(points)
    return font


def write_contact_sheet(
    images: Sequence[ExtractedImage], target: Path, title: str
) -> Path:
    """Draw ``images`` on as many A4 pages as needed."""
    writer = QPdfWriter(str(target))
    writer.setResolution(_DPI)
    writer.setPageLayout(QPageLayout(
        QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait,
        QMarginsF(10, 10, 10, 10), QPageLayout.Unit.Millimeter))
    writer.setTitle(f"{title}, contact sheet")
    writer.setCreator(config.APP_NAME)
    painter = QPainter()
    if not painter.begin(writer):
        raise OSError(f"Cannot write {target}")
    try:
        per_page = _COLUMNS * _ROWS
        pages = (len(images) - 1) // per_page + 1
        for page in range(pages):
            if page:
                writer.newPage()
            _draw_page(painter, QRectF(0, 0, writer.width(), writer.height()),
                       images, page * per_page, title, f"{page + 1}/{pages}")
    finally:
        painter.end()
    return target


def _draw_page(
    painter: QPainter, area: QRectF, images: Sequence[ExtractedImage],
    first: int, title: str, page: str,
) -> None:
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    head = area.height() * 0.05
    painter.setPen(QColor(INK))
    painter.setFont(_font("Barlow", 15, QFont.Weight.Bold))
    painter.drawText(QRectF(0, 0, area.width() * 0.7, head),
                     Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, title)
    painter.setPen(QColor(GREY))
    painter.setFont(_font("Barlow", 9, QFont.Weight.Medium))
    painter.drawText(QRectF(0, 0, area.width(), head),
                     Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                     f"{len(images)} images, sheet {page}")

    strip = (area.height() - head * 2) / _ROWS
    height = strip * 0.93
    for row in range(_ROWS):
        chunk = images[first + row * _COLUMNS: first + (row + 1) * _COLUMNS]
        if chunk:
            _draw_strip(painter, QRectF(0, head + row * strip, area.width(), height),
                        chunk, first + row * _COLUMNS)
    painter.setPen(QColor(GREY))
    painter.setFont(_font("Barlow", 8, QFont.Weight.Medium))
    painter.drawText(QRectF(0, area.height() - head, area.width(), head),
                     Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                     f"Made with ExtractorX by {config.BRAND}, {config.COMPANY_SITE}")


def _draw_strip(
    painter: QPainter, strip: QRectF, images: Sequence[ExtractedImage], first: int
) -> None:
    cell = strip.width() / _COLUMNS
    film = QRectF(strip.left(), strip.top(), cell * len(images), strip.height())
    painter.fillRect(film, QColor(INK))
    hole_w, hole_h = cell / 14, strip.height() * 0.045
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("white"))
    for i in range(7 * len(images)):
        x = film.left() + (i + 0.5) * cell / 7 - hole_w / 2
        for y in (film.top() + hole_h * 0.6, film.bottom() - hole_h * 1.6):
            painter.drawRoundedRect(QRectF(x, y, hole_w, hole_h), 2, 2)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    for i, image in enumerate(images):
        box = QRectF(film.left() + i * cell, film.top() + hole_h * 2.2,
                     cell, strip.height() - hole_h * 4.4)
        label_h = box.height() * 0.12
        frame = box.adjusted(cell * 0.04, 0, -cell * 0.04, -label_h)
        reader = QImageReader(str(image.saved_path))
        reader.setAutoTransform(True)
        size = reader.size()
        if size.isValid() and max(size.width(), size.height()) > _LONGEST:
            reader.setScaledSize(size.scaled(
                _LONGEST, _LONGEST, Qt.AspectRatioMode.KeepAspectRatio))
        picture = reader.read()
        if not picture.isNull():
            fit = picture.size().scaled(frame.size().toSize(),
                                        Qt.AspectRatioMode.KeepAspectRatio)
            spot = QRectF(frame.center().x() - fit.width() / 2,
                          frame.center().y() - fit.height() / 2,
                          fit.width(), fit.height())
            if picture.hasAlphaChannel():
                painter.fillRect(spot, QColor("white"))
            else:  # JPEG inside the PDF keeps it small
                picture = picture.convertToFormat(picture.Format.Format_RGB32)
            painter.drawImage(spot, picture)
        painter.setPen(QColor(EDGE))
        painter.setFont(_font("Barlow Condensed", 7.5, QFont.Weight.DemiBold))
        label = QRectF(frame.left(), box.bottom() - label_h, frame.width(), label_h)
        painter.drawText(label, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                         f"{first + i + 1}   {image.where}")
        painter.drawText(label, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                         f"{image.width}×{image.height}" if image.width
                         else format_size(image.size_bytes))
        if image.is_duplicate:
            painter.setPen(QPen(QColor(MARK), 5, c=Qt.PenCapStyle.RoundCap))
            mark = frame.adjusted(*([cell * 0.14] * 2), *([-cell * 0.14] * 2))
            painter.drawLine(mark.topLeft(), mark.bottomRight())
            painter.drawLine(mark.topRight(), mark.bottomLeft())
