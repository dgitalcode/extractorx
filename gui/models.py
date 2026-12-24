"""Lists shown by the interface: the documents and the frames on the sheet."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QAbstractListModel, QByteArray, QModelIndex, Qt, QUrl

from core.analysis import FAMILIES, Look, has_family, looks_same
from core.extractor import ExtractedImage
from core.text import fold

#: Pictures up to this many pixels on the longest side are icons, bullets or logos.
SMALL_SIDE = 96

_ROLE = Qt.ItemDataRole.UserRole


class _ListModel(QAbstractListModel):
    """List model whose rows are objects and whose roles are attribute names."""

    ROLES: tuple[str, ...] = ()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.rows: List[Any] = []

    def roleNames(self) -> Dict[int, QByteArray]:
        return {_ROLE + i: QByteArray(name.encode()) for i, name in enumerate(self.ROLES)}

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index: QModelIndex, role: int = 0) -> Any:
        if not index.isValid() or not 0 <= role - _ROLE < len(self.ROLES):
            return None
        return getattr(self.rows[index.row()], self.ROLES[role - _ROLE])

    def changed(self, row: int) -> None:
        index = self.index(row)
        self.dataChanged.emit(index, index)


@dataclass
class Document:
    path: Path
    state: str = "waiting"  # waiting, reading, done, failed, locked, stopped
    images: int = 0
    skipped: int = 0
    error: str = ""
    folder: Optional[Path] = None
    password: str = field(default="", repr=False)

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def kind(self) -> str:
        return self.path.suffix[1:].upper()


class Documents(_ListModel):
    ROLES = ("name", "kind", "state", "images", "skipped", "error")

    def add(self, paths: List[Path]) -> int:
        known = {d.path for d in self.rows}
        new = [p for p in dict.fromkeys(paths) if p not in known]
        if new:
            self.beginInsertRows(QModelIndex(), len(self.rows), len(self.rows) + len(new) - 1)
            self.rows += [Document(p) for p in new]
            self.endInsertRows()
        return len(new)

    def clear(self) -> None:
        self.beginResetModel()
        self.rows = []
        self.endResetModel()


@dataclass(eq=False)
class Frame:
    """One extracted image on the sheet."""

    image: ExtractedImage
    look: Optional[Look]
    number: int = 0
    picked: bool = False
    #: The frame this one repeats, or None when it is the one to keep.
    leader: Optional["Frame"] = None
    exact: bool = False
    #: Words read inside the picture. They arrive after the picture itself.
    text: str = ""
    born: float = field(default_factory=time.monotonic)

    @property
    def pixels(self) -> int:
        return self.image.width * self.image.height

    @property
    def small(self) -> bool:
        """An icon, bullet or small logo. Drawings have no pixel size: never small."""
        return 0 < max(self.image.width, self.image.height) <= SMALL_SIDE

    @property
    def preview(self) -> QUrl:
        path = self.look.preview if self.look else self.image.saved_path
        return QUrl.fromLocalFile(str(path))

    @property
    def seeThrough(self) -> bool:
        return self.look is None or self.look.preview.suffix == ".png"

    @property
    def copyOf(self) -> int:
        return self.leader.number if self.leader else 0

    @property
    def fresh(self) -> bool:
        return time.monotonic() - self.born < 1.0

    @property
    def place(self) -> str:
        return self.image.where

    @property
    def format(self) -> str:
        return self.image.format_folder

    @property
    def haystack(self) -> str:
        image = self.image
        return fold(f"{image.source_document} {image.where} {image.format_folder} {self.text}")


class Sheet(_ListModel):
    """All frames, and the filtered rows the table shows."""

    ROLES = ("number", "preview", "picked", "copyOf", "fresh", "place", "format", "seeThrough")

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.frames: List[Frame] = []
        self.query, self.family, self.view = "", "", "all"
        self.hide_small = False

    def _in_view(self, frame: Frame) -> bool:
        if self.hide_small and frame.small:
            return False
        return self.view == "all" or (frame.leader is None) == (self.view == "unique")

    def _fits(self, frame: Frame) -> bool:
        if not self._in_view(frame):
            return False
        if self.family and not (frame.look and has_family(frame.look, self.family)):
            return False
        return all(word in frame.haystack for word in fold(self.query).split())

    def refresh(self) -> None:
        self.beginResetModel()
        self.rows = [f for f in self.frames if self._fits(f)]
        if self.family:  # the strongest match first
            self.rows.sort(key=lambda f: -f.look.families[self.family])
        self.endResetModel()

    def filter(self, **changes: Any) -> None:
        for key, value in changes.items():
            setattr(self, key, value)
        self.refresh()

    def clear(self) -> None:
        self.frames = []
        self.query, self.family, self.view = "", "", "all"
        self.hide_small = False
        self.refresh()

    def add(self, frame: Frame, twin: Optional[Frame], exact: bool) -> None:
        """Add a frame; the larger of two similar pictures becomes the leader."""
        frame.number = len(self.frames) + 1
        self.frames.append(frame)
        if twin is not None:
            twin = twin.leader or twin
            if not exact and frame.pixels > twin.pixels:
                for other in self.frames:
                    if other is twin or other.leader is twin:
                        other.leader = frame
                        if other in self.rows:
                            self.changed(self.rows.index(other))
            else:
                frame.leader, frame.exact = twin, exact
        if self._fits(frame):
            row = len(self.rows)
            self.beginInsertRows(QModelIndex(), row, row)
            self.rows.append(frame)
            self.endInsertRows()

    def set_text(self, frame: Frame, text: str) -> None:
        """Store the words of a picture; it may match the current search now."""
        frame.text = text
        if self.query and frame not in self.rows and self._fits(frame):
            if self.family:
                self.refresh()
                return
            row = sum(f.number < frame.number for f in self.rows)
            self.beginInsertRows(QModelIndex(), row, row)
            self.rows.insert(row, frame)
            self.endInsertRows()

    def set_picked(self, frames: List[Frame], picked: bool) -> None:
        for frame in frames:
            frame.picked = picked
        if self.rows:
            self.dataChanged.emit(self.index(0), self.index(len(self.rows) - 1))

    def copies(self, frame: Frame) -> List[Frame]:
        """Every other frame that shows the same picture."""
        leader = frame.leader or frame
        return [f for f in self.frames
                if f is not frame and (f is leader or f.leader is leader)]

    def families(self) -> List[Dict[str, Any]]:
        counts = dict.fromkeys(FAMILIES, 0)
        for frame in filter(self._in_view, self.frames):
            for name in frame.look.families if frame.look else ():
                counts[name] += has_family(frame.look, name)
        return [{"name": n, "count": c} for n, c in counts.items()
                if c or n == self.family]


def find_twin(frames: List[Frame], image: ExtractedImage, look: Optional[Look]
              ) -> tuple[Optional[Frame], bool]:
    """The frame that already shows this picture, and whether the file is identical."""
    for frame in frames:
        if frame.image.sha256 == image.sha256:
            return frame, True
    if look is not None:
        for frame in frames:
            if frame.leader is None and frame.look and looks_same(frame.look, look):
                return frame, False
    return None, False
