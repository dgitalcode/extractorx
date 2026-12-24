"""
D-GITALCODE ExtractorX - Path utilities.

Path normalization, unique-name generation and safe filesystem helpers.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

_RESERVED_NAMES = {"CON", "PRN", "AUX", "NUL",
                   *(f"{n}{i}" for n in ("COM", "LPT") for i in range(1, 10))}


def ensure_directory(directory: Path) -> Path:
    """Create ``directory`` (and parents) if needed and return it."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def sanitize_filename(name: str, replacement: str = "_") -> str:
    """Strip characters that are invalid in filenames on common platforms."""
    cleaned = _INVALID_FILENAME_CHARS.sub(replacement, name).strip(". ")
    if cleaned.split(".")[0].upper() in _RESERVED_NAMES:
        cleaned = f"_{cleaned}"
    # Long names plus the image name can pass Windows' 260 character limit.
    return cleaned[:80].rstrip(". ") or "unnamed"


def unique_path(path: Path) -> Path:
    """Return ``path`` unchanged if free, else append ``_1``, ``_2``, ..."""
    if not path.exists():
        return path
    counter = 1
    while True:
        candidate = path.with_name(f"{path.stem}_{counter}{path.suffix}")
        if not candidate.exists():
            return candidate
        counter += 1


def open_in_file_explorer(directory: Path) -> bool:
    """Open ``directory`` in the platform file explorer.

    Returns:
        True when the command was dispatched successfully.
    """
    directory = Path(directory)
    if not directory.exists():
        return False
    try:
        if sys.platform == "win32":
            os.startfile(directory)  # noqa: S606 - intended behaviour
        elif sys.platform == "darwin":
            subprocess.run(["open", str(directory)], check=False)
        else:
            subprocess.run(["xdg-open", str(directory)], check=False)
        return True
    except OSError:
        return False
