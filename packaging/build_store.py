"""Builds dist/ExtractorX.msix for the Microsoft Store.

The Store signs the package, so no certificate is needed. The identity values are
the ones Partner Center shows under "Product identity"; they are public.

    python packaging/build_store.py
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config  # noqa: E402

LANGUAGES = {"EN": "en-us", "FR": "fr-fr", "AR": "ar-sa", "ES": "es-es",
             "PT": "pt-br", "DE": "de-de", "IT": "it-it"}
ASSETS = {"StoreLogo": 50, "Square44x44Logo": 44, "Square150x150Logo": 150}
KITS = Path(r"C:\Program Files (x86)\Windows Kits\10\bin")


def build_program(work: Path) -> Path:
    """A folder instead of one EXE: nothing to unpack, so it starts much faster."""
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir", "--windowed",
        "--name", "ExtractorX", "--icon", str(config.APP_ICON),
        "--add-data", f"{ROOT / 'resources'};resources",
        "--add-data", f"{ROOT / 'gui' / 'qml'};gui/qml",
        "--add-data", f"{ROOT / 'packaging' / 'licenses'};licenses",
        "--add-data", f"{ROOT / 'LICENSE'};licenses", "--add-data", f"{ROOT / 'THIRD_PARTY.md'};licenses",
        "--copy-metadata", "pillow", "--copy-metadata", "openpyxl", "--copy-metadata", "et_xmlfile",
        "--copy-metadata", "winrt-runtime",
        "--exclude-module", "tkinter", "--collect-submodules", "winrt",
        "--distpath", str(work / "program"), "--workpath", str(work / "build"),
        "--specpath", str(work), "--log-level", "WARN", str(ROOT / "main.py"),
    ], check=True, cwd=ROOT)
    return work / "program" / "ExtractorX"


def write_manifest(folder: Path, name: str, publisher: str, publisher_name: str) -> None:
    from xml.sax.saxutils import escape
    text = (ROOT / "packaging" / "AppxManifest.xml").read_text("utf-8")
    codes = sorted((p.stem.upper() for p in config.LANGUAGES_DIR.glob("*.json")),
                   key=lambda c: c != "EN")  # the first one is the default
    values = {
        "NAME": escape(name), "PUBLISHER": escape(publisher, {'"': "&quot;"}),
        "PUBLISHER_NAME": escape(publisher_name), "VERSION": f"{config.APP_VERSION}.0",
        "LANGUAGES": "\n".join(f'    <Resource Language="{LANGUAGES[c]}" />' for c in codes),
        "FILE_TYPES": "\n".join(f"              <uap:FileType>{e}</uap:FileType>"
                                for e in config.SUPPORTED_DOC_EXTENSIONS),
    }
    for key, value in values.items():
        text = text.replace(f"@{key}@", value)
    (folder / "AppxManifest.xml").write_text(text, "utf-8")


def write_assets(folder: Path) -> None:
    folder.mkdir(exist_ok=True)
    with Image.open(config.APP_ICON) as icon:
        largest = icon.convert("RGBA")
    for name, side in ASSETS.items():
        largest.resize((side, side), Image.Resampling.LANCZOS).save(folder / f"{name}.png")


def main() -> int:
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("--name", default="D-GITALCODE.ExtractorX")
    options.add_argument("--publisher", default="CN=30148DE9-ECFE-4973-94A3-8DE9CF022E31")
    options.add_argument("--publisher-name", default=config.BRAND)
    options.add_argument("--work", type=Path, default=ROOT / "build" / "store")
    options.add_argument("--out", type=Path, default=ROOT / "dist" / "ExtractorX.msix")
    chosen = options.parse_args()

    tools = sorted(KITS.glob("10.*/x64/makeappx.exe"))
    if not tools:
        print("makeappx.exe is missing. Install the Windows SDK.")
        return 1
    chosen.work.mkdir(parents=True, exist_ok=True)
    program = build_program(chosen.work.resolve())
    write_manifest(program, chosen.name, chosen.publisher, chosen.publisher_name)
    write_assets(program / "Assets")
    chosen.out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(tools[-1]), "pack", "/o", "/d", str(program),
                    "/p", str(chosen.out)], check=True, stdout=subprocess.DEVNULL)
    print(f"Ready: {chosen.out} ({chosen.out.stat().st_size / 1e6:.0f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
