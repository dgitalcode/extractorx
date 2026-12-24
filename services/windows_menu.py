"""The "Extract pictures" entry in the Windows right-click menu.

Written for the current user only, so no administrator rights are needed.
"""

from __future__ import annotations

import sys
from pathlib import Path

import config

try:
    import winreg
except ImportError:  # not Windows
    winreg = None

_ROOT = r"Software\Classes"
_NAME = "ExtractorX"


def _keys() -> list[str]:
    kinds = [rf"SystemFileAssociations\{e}" for e in config.SUPPORTED_DOC_EXTENSIONS]
    return [rf"{_ROOT}\{kind}\shell\{_NAME}" for kind in kinds + ["Directory"]]


def command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" "%1"'
    python = Path(sys.executable).with_name("pythonw.exe")
    return f'"{python}" "{config.BASE_DIR / "main.py"}" "%1"'


def _from_store() -> bool:
    """Windows keeps the registry of Store apps to themselves: Explorer never sees it."""
    import ctypes
    length = ctypes.c_uint32(0)
    no_package = 15700
    return ctypes.windll.kernel32.GetCurrentPackageFullName(
        ctypes.byref(length), None) != no_package


def supported() -> bool:
    return winreg is not None and not _from_store()


def installed() -> bool:
    """True when the menu opens this copy of the program."""
    if winreg is None:
        return False
    try:
        return winreg.QueryValue(winreg.HKEY_CURRENT_USER, _keys()[0] + r"\command") == command()
    except OSError:
        return False


def install(label: str) -> None:
    """Add the entry, or refresh its text and the path of the program."""
    icon = sys.executable if getattr(sys, "frozen", False) else str(config.APP_ICON)
    for key in _keys():
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as entry:
            winreg.SetValueEx(entry, "", 0, winreg.REG_SZ, label)
            winreg.SetValueEx(entry, "Icon", 0, winreg.REG_SZ, icon)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key + r"\command") as entry:
            winreg.SetValueEx(entry, "", 0, winreg.REG_SZ, command())


def remove() -> None:
    for key in _keys():
        for name in (key + r"\command", key):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, name)
            except FileNotFoundError:
                pass
