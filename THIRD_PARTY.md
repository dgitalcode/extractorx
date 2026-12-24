# Third-party software

The source code of ExtractorX is under the [MIT License](LICENSE).

The Windows app (EXE and Microsoft Store package) also contains the libraries below. PyMuPDF is under the GNU AGPL 3.0, so **the Windows app as a whole is distributed under the terms of the GNU AGPL 3.0**. Its complete source is this repository: <https://github.com/dgitalcode/extractorx>.

| Component | License |
|---|---|
| [PyMuPDF and MuPDF](https://github.com/pymupdf/PyMuPDF) | GNU AGPL 3.0 |
| [Qt and PySide6](https://doc.qt.io/qtforpython-6/) | GNU LGPL 3.0 |
| [Pillow](https://github.com/python-pillow/Pillow) | MIT-CMU |
| [openpyxl](https://foss.heptapod.net/openpyxl/openpyxl), et_xmlfile | MIT |
| [PyWinRT](https://github.com/pywinrt/pywinrt) | MIT |
| [Python](https://docs.python.org/3/license.html) | PSF License |
| [PyInstaller](https://pyinstaller.org) loader | GPL 2.0 with an exception for packaged apps |
| Barlow, IBM Plex Sans Arabic | SIL Open Font License, texts in `resources/fonts` |

The full texts of the GNU licenses are in `packaging/licenses`, and in the `licenses` folder of the Windows app. The Qt libraries are separate DLL files in the Store package. To use a changed version of a library, build the app again with `packaging/build_store.py` or `build_exe.bat`.
