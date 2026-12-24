"""Starts Qt, loads the fonts and opens the main window."""

from __future__ import annotations

import os
import sys
from typing import Sequence

from PySide6.QtCore import QUrl
from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

import config
from gui.studio import Studio
from services import single_window
from services.logging_service import LoggingService

QML_DIR = config.BASE_DIR / "gui" / "qml"


def create_app(arguments: Sequence[str]) -> tuple[QGuiApplication, QQmlApplicationEngine, Studio]:
    """Build the application without entering the event loop."""
    if sys.platform == "win32":  # own taskbar icon instead of Python's
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("dgitalcode.extractorx")
    app = QGuiApplication(list(arguments))
    app.setApplicationName(config.PRODUCT_NAME)
    app.setApplicationVersion(config.APP_VERSION)
    app.setOrganizationName(config.BRAND)
    app.setWindowIcon(QIcon(str(config.APP_ICON)))
    for font in config.FONTS_DIR.glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(font))
    QFont.insertSubstitutions("Barlow", ["IBM Plex Sans Arabic", "Segoe UI"])
    QFont.insertSubstitutions("Barlow Condensed", ["IBM Plex Sans Arabic", "Segoe UI"])
    app.setFont(QFont("Barlow"))
    QQuickStyle.setStyle("Basic")

    studio = Studio()
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("studio", studio)
    engine.warnings.connect(lambda found: [
        LoggingService.get_logger().error("Interface: %s", w.toString()) for w in found])
    engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
    if not engine.rootObjects():
        raise RuntimeError("The interface could not be loaded")
    return app, engine, studio


def run(arguments: Sequence[str]) -> int:
    # Another start may use another folder: hand over full paths.
    documents = [os.path.abspath(a) for a in arguments[1:] if not a.startswith("-")]
    if single_window.hand_over(documents):
        return 0
    app, engine, studio = create_app(arguments)
    # Several files opened together start several copies: the first one to listen wins.
    if not single_window.listen(studio.receive) and single_window.hand_over(documents):
        studio.close()
        return 0
    studio.remove_leftovers()
    if documents:  # "Open with", or files dropped on the EXE
        studio.addUrls([QUrl.fromLocalFile(d) for d in documents])
    code = app.exec()
    studio.close()
    del engine
    return code
