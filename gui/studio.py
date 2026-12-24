"""The object the interface talks to. Every slot and property is used in qml/."""

from __future__ import annotations

import queue
import shutil
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from PySide6.QtCore import Property, QMimeData, QObject, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication, QImageReader

import config
from core.analysis import describe
from core.extractor import ExtractedImage, ExtractionResult, ExtractionSummary
from core.file_handler import FileHandler
from core import text as words
from gui.models import Documents, Frame, Sheet, find_twin
from services.batch_service import BatchCallbacks, BatchService
from services.export_service import ExportResult, export_images
from services.history_service import HistoryService
from services.logging_service import LoggingService
from services import windows_menu
from services.settings_service import SettingsService
from utils.format_utils import format_size
from utils.path_utils import open_in_file_explorer


ROOM_PREFIX = "extractorx_"


class Studio(QObject):
    """State of the application, and the actions a person can take."""

    changed = Signal()
    languageChanged = Signal()
    settingsChanged = Signal()
    #: text, kind ("done", "problem"), and a path to open (or "")
    notice = Signal(str, str, str)

    # Worker threads only emit these; Qt delivers them on the main thread.
    _file_started = Signal(int)
    _image_found = Signal(object, object)
    _file_finished = Signal(int, object)
    _batch_finished = Signal(object)
    _text_read = Signal(object, str)
    _handed_over = Signal("QVariantList")
    #: Bring the window to the front.
    raised = Signal()
    _export_step = Signal(int)
    _export_finished = Signal(object)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._log = LoggingService.get_logger()
        self._settings = SettingsService(self._log)
        self._history = HistoryService(self._log)
        self._files = FileHandler(self._log)
        self._batch = BatchService(self._log)
        self._documents, self._sheet = Documents(self), Sheet(self)
        # Nothing reaches the user's folders before an export: the pictures on the
        # table live here, and the folder goes when the window closes.
        self._room = Path(tempfile.mkdtemp(prefix=ROOM_PREFIX))
        self._previews, self._pictures = self._room / "previews", self._room / "pictures"
        self._previews.mkdir()
        self._exporter: Optional[threading.Thread] = None
        self._busy = False
        self._export_done = self._export_total = 0
        self._batch_rows: List[int] = []
        self._clear_when_stopped = False
        self._can_read = words.available()
        self._to_read: "queue.SimpleQueue[Optional[Frame]]" = queue.SimpleQueue()
        self._unread = 0
        config.Translator.set_language(self._settings.settings.language)
        # Many images arrive per second: refresh the counters a few times, not each time.
        self._refresh = QTimer(self, singleShot=True, interval=80)
        self._refresh.timeout.connect(self.changed)

        queued = Qt.ConnectionType.QueuedConnection
        self._file_started.connect(self._on_file_started, queued)
        self._image_found.connect(self._on_image_found, queued)
        self._file_finished.connect(self._on_file_finished, queued)
        self._batch_finished.connect(self._on_batch_finished, queued)
        self._text_read.connect(self._on_text_read, queued)
        self._handed_over.connect(self._on_handed_over, queued)
        self._export_step.connect(self._on_export_step, queued)
        self._export_finished.connect(self._on_export_finished, queued)

        if self._can_read:
            threading.Thread(target=self._read_texts, daemon=True,
                             name="ExtractorX-Text").start()

    def close(self) -> None:
        """Stop the work, let a running export finish, and remove the temporary files."""
        self._sheet.frames = []  # the reader skips what is no longer on the sheet
        self._to_read.put(None)
        self._batch.cancel()
        self._batch.wait(5)
        if self._exporter is not None:
            self._exporter.join()
        shutil.rmtree(self._room, ignore_errors=True)

    @staticmethod
    def remove_leftovers() -> None:
        """Delete the temporary files of a window that was killed, a day later or more."""
        for room in Path(tempfile.gettempdir()).glob(f"{ROOM_PREFIX}*"):
            try:
                if room.is_dir() and time.time() - room.stat().st_mtime > 86400:
                    shutil.rmtree(room, ignore_errors=True)
            except OSError:
                pass

    # ---------------------------------------------------------- properties

    documents = Property(QObject, lambda self: self._documents, constant=True)
    sheet = Property(QObject, lambda self: self._sheet, constant=True)
    version = Property(str, lambda self: config.APP_VERSION, constant=True)
    t = Property("QVariantMap", lambda self: config.Translator.strings(),
                 notify=languageChanged)
    rtl = Property(bool, lambda self: config.Translator.current() == "AR",
                   notify=languageChanged)
    settings = Property("QVariantMap", lambda self: dict(vars(self._settings.settings)),
                        notify=settingsChanged)

    exportFolder = Property(QUrl, lambda self: QUrl.fromLocalFile(
        self._settings.settings.output_dir), notify=settingsChanged)
    busy = Property(bool, lambda self: self._busy, notify=changed)
    imageCount = Property(int, lambda self: len(self._sheet.frames), notify=changed)
    shownCount = Property(int, lambda self: len(self._sheet.rows), notify=changed)
    copyCount = Property(
        int, lambda self: sum(f.leader is not None for f in self._sheet.frames),
        notify=changed)
    smallCount = Property(int, lambda self: sum(f.small for f in self._sheet.frames),
                          notify=changed)
    hideSmall = Property(bool, lambda self: self._sheet.hide_small, notify=changed)
    fileFilter = Property(str, lambda self: " ".join(
        f"*{e}" for e in config.SUPPORTED_DOC_EXTENSIONS), constant=True)
    pickedCount = Property(int, lambda self: sum(f.picked for f in self._sheet.frames),
                           notify=changed)
    families = Property("QVariantList", lambda self: self._sheet.families(), notify=changed)
    family = Property(str, lambda self: self._sheet.family, notify=changed)
    view = Property(str, lambda self: self._sheet.view, notify=changed)
    query = Property(str, lambda self: self._sheet.query, notify=changed)
    canRead = Property(bool, lambda self: self._can_read, constant=True)
    unread = Property(int, lambda self: self._unread, notify=changed)
    menuPossible = Property(bool, lambda self: windows_menu.supported(), constant=True)
    menuInstalled = Property(bool, lambda self: windows_menu.installed(),
                             notify=settingsChanged)
    exportDone = Property(int, lambda self: self._export_done, notify=changed)
    exportTotal = Property(int, lambda self: self._export_total, notify=changed)
    history = Property("QVariantList", lambda self: [
        {"date": e.date, "files": e.files, "images": e.total_images, "path": e.output_dir}
        for e in self._history.entries], notify=changed)

    @Slot(str, int, result=str)
    def count(self, noun: str, number: int) -> str:
        """"1 image", "7 images", in the current language."""
        language = config.Translator.current()
        many = {"AR": 3 <= number <= 10, "FR": number > 1, "PT": number > 1}.get(language, number != 1)
        text = config.Translator.text(f"{noun}_{'many' if many else 'one'}")
        return text.replace("%1", str(number))

    @Slot(str, result=str)
    def place(self, where: str) -> str:
        """Translate "Page 3" and "Slide 2"."""
        word, _, rest = where.partition(" ")
        return f"{config.Translator.text(word.lower())} {rest}" if rest else where

    # ----------------------------------------------------------- documents

    @Slot("QVariantList")
    def addUrls(self, urls: List[Any]) -> None:
        """Add files and folders, and start reading them."""
        paths: List[Path] = []
        for url in urls:
            path = Path((url if isinstance(url, QUrl) else QUrl(str(url))).toLocalFile())
            if path.is_dir():
                paths += self._files.find_documents(path)
            elif self._files.is_supported_document(path):
                paths.append(path)
        if not paths:
            kinds = ", ".join(e[1:].upper() for e in config.SUPPORTED_DOC_EXTENSIONS)
            self.notice.emit(self._text("unsupported", kinds), "problem", "")
            return
        self._documents.add(paths)
        self._start_waiting()

    @Slot()
    def stop(self) -> None:
        self._batch.cancel()

    @Slot()
    def newSheet(self) -> None:
        """Empty the table. Exported files stay on disk."""
        if self._busy or self._export_total:  # an export still needs the pictures
            self._clear_when_stopped = True
            self._batch.cancel()
            return
        self._documents.clear()
        self._sheet.clear()
        self._unread = 0
        # What is still being drawn or read stays; close() removes the whole folder.
        for folder in (self._previews, self._pictures):
            shutil.rmtree(folder, ignore_errors=True)
        self._previews.mkdir(exist_ok=True)
        self.changed.emit()

    @Slot(int)
    def openDocumentFolder(self, row: int) -> None:
        """Show where the document itself is."""
        self.openPath(str(self._documents.rows[row].path))

    @Slot(int, str)
    def unlock(self, row: int, password: str) -> None:
        """Try a protected document again with this password."""
        if not password or not 0 <= row < len(self._documents.rows):
            return
        document = self._documents.rows[row]
        if document.state == "locked":
            document.password, document.state = password, "waiting"
            self._documents.changed(row)
            self._start_waiting()

    def _start_waiting(self) -> None:
        rows = self._documents.rows
        batch_rows = [i for i, d in enumerate(rows) if d.state == "waiting"]
        waiting = [rows[i] for i in batch_rows]
        if self._busy or not waiting:
            return
        self._batch_rows = batch_rows
        self._busy = True
        known: List[Frame] = list(self._sheet.frames)

        def on_image(_index: int, image: ExtractedImage) -> None:
            look = describe(image.saved_path, self._previews, uuid.uuid4().hex)
            twin, exact = find_twin(known, image, look)
            frame = Frame(image, look)
            known.append(frame)
            self._image_found.emit(frame, (twin, exact))

        self._batch.start(
            [d.path for d in waiting],
            self._pictures,
            BatchCallbacks(self._file_started.emit, on_image,
                           self._file_finished.emit, self._batch_finished.emit),
            "keep", {d.path: d.password for d in waiting if d.password})
        for document in waiting:  # not kept longer than needed
            document.password = ""
        self.changed.emit()

    def _on_file_started(self, index: int) -> None:
        self._set_state(index, "reading")

    def _on_image_found(self, frame: Frame, twin: Any) -> None:
        self._sheet.add(frame, *twin)
        if self._can_read and frame.look and not frame.small:
            self._unread += 1
            self._to_read.put(frame)
        for row, document in enumerate(self._documents.rows):
            if document.state == "reading":
                document.images += 1
                self._documents.changed(row)
        if not self._refresh.isActive():
            self._refresh.start()

    def _read_texts(self) -> None:
        """Worker: read the words of each picture, one at a time."""
        known: Dict[str, str] = {}
        while (frame := self._to_read.get()) is not None:
            if frame not in self._sheet.frames:
                continue
            key = frame.image.sha256
            if key not in known:
                try:
                    known[key] = words.read_text(frame.image.saved_path)
                except Exception as exc:  # one unreadable picture must not stop the rest
                    self._log.debug("No text read from %s: %s", frame.image.saved_path, exc)
                    known[key] = ""
            self._text_read.emit(frame, known[key])

    def _on_text_read(self, frame: Frame, text: str) -> None:
        if frame not in self._sheet.frames:  # the sheet was emptied meanwhile
            return
        self._unread -= 1
        self._sheet.set_text(frame, text)
        if not self._refresh.isActive():
            self._refresh.start()

    def receive(self, paths: List[str]) -> None:
        """Files given by a second start of the program. Any thread may call this."""
        self._handed_over.emit(paths)

    def _on_handed_over(self, paths: List[str]) -> None:
        self.raised.emit()
        if paths:
            self.addUrls([QUrl.fromLocalFile(p) for p in paths])

    def _on_file_finished(self, index: int, result: ExtractionResult) -> None:
        document = self._documents.rows[self._batch_rows[index]]
        document.images, document.skipped = result.total_images, result.skipped
        document.error = result.error or ""
        self._set_state(index, "locked" if result.locked else "failed" if result.error else
                        "stopped" if result.cancelled else "done")

    def _set_state(self, index: int, state: str) -> None:
        row = self._batch_rows[index]
        self._documents.rows[row].state = state
        self._documents.changed(row)

    def _on_batch_finished(self, summary: ExtractionSummary) -> None:
        self._batch.wait(5)  # the thread ends right after this signal
        self._busy = False
        cancelled = len(summary.results) == 0 or any(r.cancelled for r in summary.results)
        if self._clear_when_stopped:
            self._clear_when_stopped = False
            self.newSheet()
            return
        if summary.total_images:
            self.notice.emit(self._text("finished", self.count("image", len(self._sheet.frames))),
                             "done", "")
        if cancelled:
            for row, document in enumerate(self._documents.rows):
                if document.state == "waiting":
                    document.state = "stopped"
                    self._documents.changed(row)
        self.changed.emit()
        self._start_waiting()

    # --------------------------------------------------------------- sheet

    @Slot(str)
    def search(self, text: str) -> None:
        self._refilter(query=text)

    @Slot(str)
    def showFamily(self, name: str) -> None:
        self._refilter(family="" if name == self._sheet.family else name)

    @Slot(str)
    def showView(self, name: str) -> None:
        self._refilter(view=name)

    @Slot()
    def clearFilters(self) -> None:
        self._refilter(query="", family="", view="all", hide_small=False)

    @Slot(bool)
    def showSmall(self, shown: bool) -> None:
        """Show or hide icons, bullets and small logos."""
        self._refilter(hide_small=not shown)

    def _refilter(self, **changes: Any) -> None:
        self._sheet.filter(**changes)
        self.changed.emit()

    @Slot(int)
    def togglePick(self, row: int) -> None:
        if 0 <= row < len(self._sheet.rows):
            frame = self._sheet.rows[row]
            frame.picked = not frame.picked
            self._sheet.changed(row)
            self.changed.emit()

    @Slot(bool)
    def pickAll(self, picked: bool) -> None:
        """Pick everything shown, or clear every pick."""
        self._sheet.set_picked(self._sheet.rows if picked else self._sheet.frames, picked)
        self.changed.emit()

    @Slot(int, result="QVariantMap")
    def details(self, row: int) -> Dict[str, Any]:
        """Everything the side panel shows about one image."""
        if not 0 <= row < len(self._sheet.rows):
            return {}
        frame = self._sheet.rows[row]
        image = frame.image
        version = ("" if not self._sheet.copies(frame) else "exact_copy" if frame.exact
                   else "smaller_copy" if frame.leader else "best_copy")
        return {
            "number": frame.number, "preview": frame.preview,
            "seeThrough": frame.seeThrough, "picked": frame.picked,
            "source": image.source_document, "place": self.place(image.where),
            "pixels": f"{image.width} × {image.height}" if image.width else "",
            "weight": format_size(image.size_bytes), "format": image.format_folder,
            "colours": list(frame.look.colours) if frame.look else [],
            "text": frame.text, "version": version,
            "copies": [{
                "number": c.number, "source": c.image.source_document,
                "place": self.place(c.image.where),
                "pixels": f"{c.image.width} × {c.image.height}",
            } for c in self._sheet.copies(frame)],
        }

    @Slot(int)
    def copyImage(self, row: int) -> None:
        """Put one picture on the clipboard, as an image and as a file."""
        if not 0 <= row < len(self._sheet.rows):
            return
        path = self._sheet.rows[row].image.saved_path
        if path is None or not path.is_file():
            self.notice.emit(self._text("folder_gone"), "problem", "")
            return
        content = QMimeData()
        content.setUrls([QUrl.fromLocalFile(str(path))])
        reader = QImageReader(str(path))
        reader.setAutoTransform(True)
        if path.suffix != ".svg" and not (picture := reader.read()).isNull():
            content.setImageData(picture)
        QGuiApplication.clipboard().setMimeData(content)
        self.notice.emit(self._text("image_copied"), "done", "")

    # -------------------------------------------------------------- export

    @Slot(QUrl, str, int, bool)
    def export(self, folder: QUrl, image_format: str, max_side: int, as_zip: bool) -> None:
        """Save the picks, or everything shown when nothing is picked."""
        frames = [f for f in self._sheet.frames if f.picked] or list(self._sheet.rows)
        if self._export_total or not frames:
            return
        self._export_done, self._export_total = 0, len(frames)
        images = [f.image for f in frames]
        settings = self._settings.settings
        repeats, reports = settings.duplicate_mode, list(settings.report_formats)

        def work() -> None:
            try:
                result = export_images(
                    images, Path(folder.toLocalFile()), self._log, image_format,
                    max_side, as_zip, self._export_step.emit, repeats, reports)
            except OSError as exc:
                self._log.error("Export failed: %s", exc)
                result = ExportResult(Path(folder.toLocalFile()), failed=len(images))
            self._export_finished.emit(result)

        self._exporter = threading.Thread(target=work, daemon=True, name="ExtractorX-Export")
        self._exporter.start()
        self.changed.emit()

    def _on_export_step(self, done: int) -> None:
        self._export_done = done
        self.changed.emit()

    def _on_export_finished(self, result: ExportResult) -> None:
        self._export_done = self._export_total = 0
        if result.count:
            self._history.add(result.summary)
        saved, after = self.count("image", result.count), format_size(result.bytes_after)
        if result.failed:
            self.notice.emit(
                self._text("export_failed", self.count("image", result.failed)),
                "problem", str(result.target))
        elif result.bytes_after < result.bytes_before:
            self.notice.emit(self._text("exported", saved, format_size(result.bytes_before),
                                        after), "done", str(result.target))
        else:
            self.notice.emit(self._text("exported_same", saved, after), "done",
                             str(result.target))
        if self._clear_when_stopped:
            self._clear_when_stopped = False
            self.newSheet()
        self.changed.emit()

    # -------------------------------------------------- settings and links

    @Slot(str, "QVariant")
    def set(self, key: str, value: Any) -> None:
        if key == "output_dir":
            value = QUrl(value).toLocalFile()
        self._settings.update(**{key: value})
        self.settingsChanged.emit()
        if key == "language":
            config.Translator.set_language(value)
            if windows_menu.installed():
                self.setMenu(True)  # same entry, new language
            self.languageChanged.emit()
            self.changed.emit()

    @Slot(bool)
    def setMenu(self, wanted: bool) -> None:
        """Add or remove "Extract pictures" in the Windows right-click menu."""
        try:
            windows_menu.install(self._text("menu_entry")) if wanted else windows_menu.remove()
        except OSError as exc:
            self._log.error("Right-click menu not changed: %s", exc)
            self.notice.emit(self._text("menu_failed"), "problem", "")
        self.settingsChanged.emit()

    @Slot(str, bool)
    def setReport(self, name: str, wanted: bool) -> None:
        others = [f for f in self._settings.settings.report_formats if f != name]
        self.set("report_formats", others + [name] if wanted else others)

    @Slot(result="QVariantList")
    def languages(self) -> List[str]:
        return list(config.Translator.available_languages())

    @Slot()
    def clearHistory(self) -> None:
        self._history.clear()
        self.changed.emit()

    @Slot(str)
    def openPath(self, path: str) -> None:
        target = Path(path)
        folder = target if target.is_dir() else target.parent
        if not path or not open_in_file_explorer(folder):
            self.notice.emit(self._text("folder_gone"), "problem", "")

    @Slot(str)
    def openLink(self, name: str) -> None:
        QDesktopServices.openUrl(QUrl(
            config.SOURCE_PAGE if name == "github" else config.COMPANY_SITE))

    @Slot(str)
    def copyText(self, text: str) -> None:
        QGuiApplication.clipboard().setText(text)
        self.notice.emit(self._text("text_copied"), "done", "")

    @Slot(str)
    def copyColour(self, colour: str) -> None:
        QGuiApplication.clipboard().setText(colour)
        self.notice.emit(self._text("colour_copied", colour), "done", "")

    @staticmethod
    def _text(key: str, *values: str) -> str:
        text = config.Translator.text(key)
        for number, value in enumerate(values, start=1):
            text = text.replace(f"%{number}", value)
        return text
