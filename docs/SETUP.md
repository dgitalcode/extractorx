# Setup

You need Python 3.11 or newer.

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

On macOS and Linux, activate with `source venv/bin/activate`. Version 3 was tested on Windows 11 only.

| Package | Why |
|---------|-----|
| `PySide6-Essentials` | The interface and the contact sheet PDF |
| `Pillow` | Image formats, previews and export |
| `PyMuPDF` | PDF files |
| `openpyxl` | Excel reports |

## Where files go

| | From the source | From the EXE |
|---|---|---|
| Folder the export window opens first | `output/` | The user's Pictures folder |
| Settings and logs | next to `main.py` | `%LOCALAPPDATA%\ExtractorX` |

The folder for pictures can be changed in Settings. `EXTRACTORX_OUTPUT_DIR` changes the default, and `EXTRACTORX_LOG_LEVEL` (for example `DEBUG`) the detail of the log.

## Tests and tools

```bash
pip install -r requirements-dev.txt
python -m pytest
python scripts/create_demo_samples.py <folder with .jpg files>   # sample documents in samples/
python scripts/make_icon.py                                      # draws the app icon again
```

## Windows app

`build_exe.bat` writes `dist\ExtractorX.exe` (about 90 MB). It is not signed, so Windows SmartScreen warns the first time it is opened on another computer.
