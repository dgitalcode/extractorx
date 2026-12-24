"""Drives the real interface without showing a window."""

from __future__ import annotations

import os
import time
import zipfile
from pathlib import Path

import fitz
import pytest
from PIL import Image
from PySide6.QtCore import QObject, QUrl

import config
import services.settings_service as settings_service
from conftest import data, picture
from core import text
from gui import app as app_module
from services import single_window, windows_menu


@pytest.fixture(scope="module")
def qt(tmp_path_factory):
    home = tmp_path_factory.mktemp("home")
    patch = pytest.MonkeyPatch()
    for name, value in {
        "APP_DIR": home, "LOGS_DIR": home / "logs", "SETTINGS_FILE": home / "settings.json",
        "HISTORY_FILE": home / "logs" / "history.json", "DEFAULT_OUTPUT_PARENT": home / "out",
    }.items():
        patch.setattr(config, name, value)
    config.ensure_app_directories()
    config.Translator.load()
    app, engine, studio = app_module.create_app(["test"])
    problems = []
    engine.warnings.connect(lambda found: problems.extend(w.toString() for w in found))
    studio.set("output_dir", QUrl.fromLocalFile(str(home / "out")))
    yield app, engine.rootObjects()[0], studio, problems
    studio.close()
    del engine
    patch.undo()


def until(app, done, seconds=30):
    end = time.time() + seconds
    while not done():
        assert time.time() < end, "timed out"
        app.processEvents()
        time.sleep(0.002)
    app.processEvents()


def spin(app, seconds=0.1):
    end = time.time() + seconds
    until(app, lambda: time.time() > end)


def slides(path: Path, seeds) -> QUrl:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        for seed in seeds:
            z.writestr(f"ppt/media/image{seed}.png", data(picture(seed)))
    return QUrl.fromLocalFile(str(path))


@pytest.fixture
def desk(qt):
    app, window, studio, problems = qt
    notices = []
    studio.notice.connect(lambda *n: notices.append(n))
    yield app, window, studio, notices
    until(app, lambda: not studio.busy)
    studio.clearFilters()
    studio.newSheet()
    studio.clearHistory()
    studio.set("language", "EN")
    assert problems == []


def test_read_filter_pick_and_export(desk, tmp_path):
    app, window, studio, notices = desk
    # The folder brings one document in, and the same pictures appear twice.
    (tmp_path / "folder").mkdir()
    slides(tmp_path / "folder" / "b.pptx", (1, 2))
    studio.addUrls([slides(tmp_path / "a.pptx", (1, 2, 3)),
                    QUrl.fromLocalFile(str(tmp_path / "folder"))])
    assert studio.busy
    until(app, lambda: not studio.busy)
    assert (studio.imageCount, studio.copyCount) == (5, 2)
    assert [d.state for d in studio.documents.rows] == ["done", "done"]
    assert notices[-1][1:] == ("done", "")
    # Reading writes nothing in the folders of the user.
    assert not any((config.APP_DIR / "out").iterdir()) and studio.history == []

    studio.showView("unique")
    assert studio.shownCount == 3
    studio.showView("copies")
    assert studio.shownCount == 2
    assert studio.details(0)["copies"]
    studio.showView("unique")
    for chip in list(studio.families):  # a colour's number is what a click on it shows
        studio.showFamily(chip["name"])
        assert studio.shownCount == chip["count"]
    studio.clearFilters()
    studio.search("no such name")
    assert studio.shownCount == 0
    studio.clearFilters()

    window.findChild(QObject, "grid").setProperty("currentIndex", 1)
    spin(app)
    studio.togglePick(1)
    studio.togglePick(99)  # outside the table: ignored
    assert studio.pickedCount == 1
    target = tmp_path / "picked"
    studio.export(QUrl.fromLocalFile(str(target)), "webp", 100, False)
    until(app, lambda: studio.exportTotal == 0)
    (saved,) = target.iterdir()
    with Image.open(saved) as image:
        assert image.format == "WEBP" and max(image.size) == 100
    assert "1 image" in notices[-1][0]

    studio.pickAll(False)
    studio.export(QUrl.fromLocalFile(str(target)), "original", 0, True)
    until(app, lambda: studio.exportTotal == 0)
    with zipfile.ZipFile(target / "ExtractorX_images.zip") as z:
        names = z.namelist()
        assert len(names) == 5 and sum(n.startswith("DUPLICATES/") for n in names) == 2
    assert [h["images"] for h in studio.history] == [5, 1]
    assert studio.history[0]["path"].endswith("ExtractorX_images.zip")


def test_export_with_reports_and_without_repeats(desk, tmp_path):
    app, _, studio, _ = desk
    studio.addUrls([slides(tmp_path / "a.pptx", (1, 2)), slides(tmp_path / "b.pptx", (1,))])
    until(app, lambda: not studio.busy)
    studio.set("duplicate_mode", "skip")
    studio.setReport("pdf", True)
    studio.export(QUrl.fromLocalFile(str(tmp_path / "x")), "original", 0, False)
    until(app, lambda: studio.exportTotal == 0)
    studio.setReport("pdf", False)
    studio.set("duplicate_mode", "separate")
    assert sorted(f.name for f in (tmp_path / "x").iterdir()) == [
        "Contact_Sheet.pdf", "a-001.png", "a-002.png"]


def test_new_sheet_waits_for_the_export(desk, tmp_path):
    app, _, studio, _ = desk
    studio.addUrls([slides(tmp_path / "a.pptx", range(30))])
    until(app, lambda: not studio.busy)
    studio.export(QUrl.fromLocalFile(str(tmp_path / "x")), "webp", 0, False)
    studio.newSheet()
    assert studio.exportTotal and studio.imageCount == 30
    until(app, lambda: studio.exportTotal == 0)
    assert len(list((tmp_path / "x").iterdir())) == 30
    assert studio.imageCount == 0 and not studio._pictures.exists()


def test_closing_finishes_the_export_and_leaves_nothing(qt, tmp_path):
    app = qt[0]
    studio = app_module.Studio()
    studio.addUrls([slides(tmp_path / "a.pptx", range(30))])
    until(app, lambda: not studio.busy)
    studio.export(QUrl.fromLocalFile(str(tmp_path / "x")), "webp", 0, False)
    studio.close()
    assert len(list((tmp_path / "x").iterdir())) == 30
    assert not studio._room.exists()


def test_old_temporary_folders_are_removed(tmp_path, monkeypatch):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    for name in ("extractorx_old", "extractorx_new", "other"):
        (tmp_path / name).mkdir()
    for name in ("extractorx_old", "other"):
        os.utime(tmp_path / name, (1, 1))
    app_module.Studio.remove_leftovers()
    assert sorted(f.name for f in tmp_path.iterdir()) == ["extractorx_new", "other"]


def test_add_while_busy_and_new_sheet_while_busy(desk, tmp_path):
    app, _, studio, _ = desk
    studio.addUrls([slides(tmp_path / "a.pptx", range(20))])
    studio.addUrls([slides(tmp_path / "b.pptx", range(50, 53))])
    until(app, lambda: not studio.busy)
    assert studio.imageCount == 23
    assert all(d.state == "done" for d in studio.documents.rows)

    studio.newSheet()
    assert studio.imageCount == 0
    studio.addUrls([slides(tmp_path / "c.pptx", range(60, 100))])
    until(app, lambda: studio.imageCount > 1)
    studio.newSheet()
    until(app, lambda: not studio.busy)
    assert studio.imageCount == 0 and studio.documents.rows == []


def test_stop_keeps_what_was_found(desk, tmp_path):
    app, _, studio, _ = desk
    studio.addUrls([slides(tmp_path / "a.pptx", range(40)), slides(tmp_path / "b.pptx", (90,))])
    until(app, lambda: studio.imageCount > 1)
    studio.stop()
    until(app, lambda: not studio.busy)
    assert 1 < studio.imageCount < 40
    assert [d.state for d in studio.documents.rows] == ["stopped", "stopped"]


def test_wrong_and_damaged_files(desk, tmp_path):
    app, _, studio, notices = desk
    (tmp_path / "note.txt").write_text("x")
    studio.addUrls([QUrl.fromLocalFile(str(tmp_path / "note.txt"))])
    assert notices[-1][1] == "problem" and not studio.busy
    (tmp_path / "bad.pdf").write_text("x")
    studio.addUrls([QUrl.fromLocalFile(str(tmp_path / "bad.pdf"))])
    until(app, lambda: not studio.busy)
    assert studio.documents.rows[0].state == "failed" and studio.documents.rows[0].error


def test_export_to_a_folder_that_cannot_be_written(desk, tmp_path):
    app, _, studio, notices = desk
    (tmp_path / "file").write_text("x")
    studio.addUrls([slides(tmp_path / "a.pptx", (1,))])
    until(app, lambda: not studio.busy)
    studio.export(QUrl.fromLocalFile(str(tmp_path / "file")), "original", 0, False)
    until(app, lambda: studio.exportTotal == 0)
    assert notices[-1][1] == "problem" and studio.history == []


@pytest.mark.parametrize("language", ["EN", "FR", "AR"])
def test_every_language_theme_and_panel(desk, tmp_path, language):
    app, window, studio, _ = desk
    studio.addUrls([slides(tmp_path / "a.pptx", (1, 2, 3))])
    until(app, lambda: not studio.busy)
    window.resize(1120, 680)
    studio.set("language", language)
    assert studio.rtl == (language == "AR")
    for theme in ("dark", "light"):
        studio.set("theme", theme)
        for name in ("settings", "history", ""):
            window.findChild(QObject, "panel").setProperty("name", name)
            spin(app, 0.05)


def test_locked_pdf_opens_with_its_password(desk, tmp_path):
    app, _, studio, _ = desk
    for name in ("one", "two"):
        with fitz.open() as pdf:
            pdf.new_page().insert_image(fitz.Rect(0, 0, 90, 90), stream=data(picture(ord(name[0]))))
            pdf.save(tmp_path / f"{name}.pdf", encryption=fitz.PDF_ENCRYPT_AES_256,
                     user_pw=name, owner_pw="owner")
    studio.addUrls([QUrl.fromLocalFile(str(tmp_path / "one.pdf")), slides(tmp_path / "a.pptx", (1,)),
                    QUrl.fromLocalFile(str(tmp_path / "two.pdf"))])
    until(app, lambda: not studio.busy)
    states = lambda: [d.state for d in studio.documents.rows]
    assert states() == ["locked", "done", "locked"]
    studio.unlock(2, "wrong")
    until(app, lambda: not studio.busy)
    assert states() == ["locked", "done", "locked"]
    studio.unlock(0, "one")  # the second starts while the first is being read
    studio.unlock(2, "two")
    until(app, lambda: not studio.busy)
    assert states() == ["done", "done", "done"] and studio.imageCount == 3
    assert not any(d.password for d in studio.documents.rows)


def test_hide_small_and_copy(desk, tmp_path):
    app, _, studio, notices = desk
    with zipfile.ZipFile(tmp_path / "a.docx", "w") as z:
        z.writestr("word/media/1.png", data(picture(1)))
        z.writestr("word/media/2.png", data(picture(2, (32, 32))))
    studio.addUrls([QUrl.fromLocalFile(str(tmp_path / "a.docx"))])
    until(app, lambda: not studio.busy)
    assert (studio.smallCount, studio.shownCount) == (1, 2)
    studio.showSmall(False)
    assert studio.shownCount == 1 and studio.hideSmall
    studio.clearFilters()
    assert studio.shownCount == 2
    studio.copyImage(0)
    content = app.clipboard().mimeData()
    assert content.hasImage() and content.urls()[0].toLocalFile().endswith(".png")
    assert notices[-1][1] == "done"
    studio.copyImage(99)


def test_new_sheet_while_a_preview_is_open(desk, tmp_path):
    app, _, studio, _ = desk
    studio.addUrls([slides(tmp_path / "a.pptx", (1, 2))])
    until(app, lambda: not studio.busy)
    with studio.sheet.rows[0].look.preview.open("rb"):
        studio.newSheet()
    assert studio.imageCount == 0 and studio.documents.rows == []


def written(*lines: str) -> bytes:
    """A picture with words on it, drawn by Qt so that Arabic is shaped properly."""
    from PySide6.QtCore import QBuffer, QRect, Qt
    from PySide6.QtGui import QFont, QImage, QPainter
    image = QImage(1000, 40 + 100 * len(lines), QImage.Format.Format_RGB32)
    image.fill(Qt.GlobalColor.white)
    painter = QPainter(image)
    font = QFont("IBM Plex Sans Arabic")
    font.setPixelSize(56)
    painter.setFont(font)
    for i, line in enumerate(lines):
        painter.drawText(QRect(20, 20 + 100 * i, 960, 90), Qt.AlignmentFlag.AlignCenter, line)
    painter.end()
    buffer = QBuffer()
    buffer.open(QBuffer.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(buffer.data())


needs_reader = pytest.mark.skipif(not text.available(), reason="no text recognizer here")


@needs_reader
def test_search_finds_words_inside_pictures(desk, tmp_path):
    app, _, studio, _ = desk
    with zipfile.ZipFile(tmp_path / "a.docx", "w") as z:
        z.writestr("word/media/1.png", data(picture(1)))
        z.writestr("word/media/2.png", written("Invoice total 450", "Payment received"))
        z.writestr("word/media/3.png", data(picture(3)))
    studio.search("INVOICE payment")  # typed before the words are known
    studio.addUrls([QUrl.fromLocalFile(str(tmp_path / "a.docx"))])
    until(app, lambda: not studio.busy and studio.imageCount == 3 and not studio.unread)
    assert [f.number for f in studio.sheet.rows] == [2]
    assert "Invoice" in studio.details(0)["text"]
    studio.copyText(studio.details(0)["text"])
    assert "Invoice" in app.clipboard().text()
    studio.search("invoice nothing")
    assert studio.shownCount == 0


@needs_reader
def test_new_sheet_while_text_is_read(desk, tmp_path):
    app, _, studio, _ = desk
    studio.addUrls([slides(tmp_path / "a.pptx", range(1, 9))])
    until(app, lambda: not studio.busy)
    studio.newSheet()
    assert studio.unread == 0
    studio.addUrls([slides(tmp_path / "b.pptx", (20,))])
    until(app, lambda: not studio.busy and studio.imageCount == 1 and not studio.unread)
    spin(app, 0.5)
    assert studio.unread == 0


@pytest.mark.skipif(not text.available() or not any(
    l.language_tag.startswith("ar") for l in text.OcrEngine.available_recognizer_languages),
    reason="no Arabic recognizer here")
def test_arabic_words_are_in_reading_order(qt, tmp_path):
    (tmp_path / "a.png").write_bytes(written("فاتورة المتحف رقم"))
    assert text.read_text(tmp_path / "a.png").split() == ["فاتورة", "المتحف", "رقم"]


def test_fold():
    assert text.fold("Payée À") == "payee a"
    assert text.fold("أُسْرَة") == text.fold("اسره")


def test_second_start_hands_its_files_over(desk, tmp_path, monkeypatch):
    monkeypatch.setattr(single_window, "KEY_FILE", tmp_path / "home" / "window.key")
    app, _, studio, _ = desk
    address = rf"\\.\pipe\extractorx-test-{tmp_path.name}-{time.time_ns()}"
    file = slides(tmp_path / "a.pptx", (1,)).toLocalFile()
    assert not single_window.hand_over([file], address)
    assert single_window.listen(studio.receive, address)
    assert not single_window.listen(studio.receive, address)
    raised = []
    studio.raised.connect(lambda: raised.append(1))
    assert single_window.hand_over([file], address)
    until(app, lambda: studio.imageCount == 1 and not studio.busy)
    assert raised
    # Without the key, neither side trusts the other, and the window keeps listening.
    ours = single_window.KEY_FILE
    monkeypatch.setattr(single_window, "KEY_FILE", tmp_path / "other" / "window.key")
    assert not single_window.hand_over([file], address)
    monkeypatch.setattr(single_window, "KEY_FILE", ours)
    assert single_window.hand_over([], address)


def test_silent_pipe_does_not_block_the_start(tmp_path, monkeypatch):
    from multiprocessing.connection import Listener
    monkeypatch.setattr(single_window, "KEY_FILE", tmp_path / "window.key")
    monkeypatch.setattr(single_window, "_PATIENCE", 0.5)
    address = rf"\\.\pipe\extractorx-silent-{time.time_ns()}"
    with Listener(address):
        started = time.time()
        assert not single_window.hand_over(["secret.docx"], address)
        assert time.time() - started < 5


@pytest.mark.skipif(not windows_menu.supported(), reason="Windows only")
def test_right_click_menu(monkeypatch):
    import winreg
    root = rf"Software\ExtractorX-test-{time.time_ns()}"
    monkeypatch.setattr(windows_menu, "_ROOT", root)
    try:
        assert not windows_menu.installed()
        windows_menu.install("Extract pictures")
        assert windows_menu.installed()
        key = windows_menu._keys()[-1]
        assert winreg.QueryValue(winreg.HKEY_CURRENT_USER, key) == "Extract pictures"
        assert windows_menu.command().endswith('"%1"')
        windows_menu.remove()
        windows_menu.remove()  # nothing left is fine
        assert not windows_menu.installed()
    finally:
        def drop(path):
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
                names = [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
            for name in names:
                drop(path + "\\" + name)
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
        drop(root)


def test_client_never_signs_for_an_impostor(tmp_path, monkeypatch):
    """A false window that reflects what it receives learns nothing."""
    import threading
    from multiprocessing.connection import Listener
    monkeypatch.setattr(single_window, "KEY_FILE", tmp_path / "window.key")
    address = rf"\\.\pipe\extractorx-false-{time.time_ns()}"
    received = []

    def impostor(listener):
        with listener.accept() as pipe:
            nonce = pipe.recv_bytes()
            pipe.send_bytes(nonce + single_window._sign(single_window._key(), b"client", nonce, nonce))
            try:
                received.append(pipe.recv_bytes())
            except (EOFError, OSError):
                pass

    with Listener(address) as listener:
        worker = threading.Thread(target=impostor, args=(listener,), daemon=True)
        worker.start()
        assert not single_window.hand_over(["secret.docx"], address)
        worker.join(5)
    assert not worker.is_alive() and received == []


@pytest.mark.parametrize("language", ["EN", "DE", "AR"])
def test_colours_and_filters_never_overlap(desk, tmp_path, language):
    app, window, studio, _ = desk
    file = tmp_path / "many.docx"
    with zipfile.ZipFile(file, "w") as z:
        for i, name in enumerate(("red", "orange", "yellow", "green", "teal", "blue", "purple", "brown", "white", "gray")):
            z.writestr(f"word/media/{i}.png", data(Image.new("RGB", (300, 200 + i), name)))
        z.writestr("word/media/20.png", data(picture(20, (40, 40))))
        z.writestr("word/media/30.png", data(picture(3, (640, 480))))
        z.writestr("word/media/31.png", data(picture(3, (320, 240))))
    studio.addUrls([QUrl.fromLocalFile(str(file))])
    until(app, lambda: not studio.busy)
    studio.set("language", language)
    grid = window.findChild(QObject, "grid")
    colours, filters = (window.findChild(QObject, name) for name in ("colours", "filters"))
    for index in (-1, 0):  # without and with the details beside the table
        grid.setProperty("currentIndex", index)
        for width in (1000, 1200, 1400, 1600, 1920):
            window.resize(width, 800)
            spin(app, 0.3)
            beside = abs(colours.y() - filters.y()) < 30
            if beside:
                left, right = sorted((colours, filters), key=lambda item: item.x())
                assert left.x() + left.property("implicitWidth") <= right.x() + 1, (width, index)
