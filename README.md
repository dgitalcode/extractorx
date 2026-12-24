<div align="center">

<img src="resources/icons/extractorx.png" alt="ExtractorX" width="110"/>

# ExtractorX

**Drop in your Word, PowerPoint and PDF files. Every picture inside them lands on the table.**

[![Version](https://img.shields.io/badge/version-3.2.0-ffc91f?style=flat-square)](CHANGELOG.md)
[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-0f1314?style=flat-square)](LICENSE)

![33 pictures from three documents on the light table](docs/screenshots/table.png)

</div>

Clients send photos inside documents. Saving them one by one takes an afternoon, and Word's own "Save as picture" is easy to get wrong. ExtractorX reads the documents, takes every picture out as it was stored, and lays them out like a photographer's contact sheet, so you can choose, compare and export.

Built by [D-GITALCODE](https://www.dgitalcode.com). **Need a tool like this for your own work? [Start a project](https://www.dgitalcode.com).**

## What it does

| | |
|---|---|
| **Reads 20 file types** | Word, PowerPoint, PDF, Excel, OpenDocument, EPUB, comics (CBZ) and saved e-mail (EML), one file or a whole folder |
| **Searches the words inside pictures** | Type "invoice" and see the pictures that contain it, or copy their text. It uses the text recognition built into Windows, without internet |
| **Starts from a right-click** | Turn it on in Settings, then right-click a document or a folder and choose "Extract pictures" |
| **Speaks 7 languages** | English, French, Spanish, Portuguese, German, Italian, and Arabic with a true right-to-left layout |
| **Opens protected PDFs** | Type the password in the list. It is never saved |
| **Hides the clutter** | One click hides icons, bullets and small logos |
| **Keeps the original** | Pictures are saved as they were stored in the document. PDF transparency is rebuilt |
| **Says where it was** | "Slide 12", "Page 3", next to pictures from presentations and PDFs |
| **Finds the repeats** | Also when a picture was resized or compressed again. It crosses the copy out and tells you which version is the largest |
| **Searches by color** | Click red, and see the red ones |
| **Has a loupe** | Move it over the table to look closer |
| **Exports for the web** | Original, WebP, JPG or PNG, a maximum size, a folder or one ZIP, with clear file names such as `Spring_catalog-page-3-036.webp` |
| **Prints a contact sheet** | A PDF with film strips to send to a client, plus Excel and text reports. Choose them in Settings, and they come with the export |
| **Stays private** | Everything happens on your computer. The app has no network code. See the [privacy policy](PRIVACY.md) |

| Choose with a wax pencil | Look closer |
|:---:|:---:|
| ![Pictures circled in red](docs/screenshots/pick.png) | ![The loupe over a picture](docs/screenshots/loupe.png) |
| **Search the words inside pictures** | **Search by color** |
| ![Two pictures that contain the word invoice](docs/screenshots/words.png) | ![Only the orange pictures](docs/screenshots/colour.png) |

![The Arabic interface in darkroom mode](docs/screenshots/arabic.png)

## Install it

**[Get ExtractorX from Microsoft Store](https://apps.microsoft.com/detail/9PDX3NCH7NQD)**, free, for Windows 10 and 11. Or, in a terminal:

```
winget install 9PDX3NCH7NQD --source msstore
```

## Run it from the source

Python 3.11 or newer:

```bash
git clone https://github.com/dgitalcode/extractorx.git
cd extractorx
python -m venv venv
venv\Scripts\activate          # macOS and Linux: source venv/bin/activate
pip install -r requirements.txt
python main.py
```

Windows app in one file (`dist\ExtractorX.exe`):

```bat
pip install -r requirements-dev.txt
build_exe.bat
```

Version 3 was tested on Windows 11. More detail: [docs/SETUP.md](docs/SETUP.md).

## Use it

1. Drop documents or a folder on the window.
2. Click the pictures you want. A red ring marks each one.
3. Choose the format and the size, then **Export**. With nothing picked, everything shown is exported. Nothing is saved before that.

Keys: arrows to move, `Space` to pick, `L` for the loupe, `Ctrl+C` to copy the picture, `Ctrl+A` to pick everything shown, `Ctrl+O` to add documents.

## How it is built

Python, [Qt Quick](https://doc.qt.io/qtforpython-6/) (PySide6), Pillow, PyMuPDF and openpyxl. The reading engine in `core/` knows nothing about the interface. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/API.md](docs/API.md) and [docs/SECURITY.md](docs/SECURITY.md).

```bash
python -m pytest      # the engine, and the real interface without a window
```

## Credits

The photographs in the screenshots are from [The Metropolitan Museum of Art](https://www.metmuseum.org/about-the-met/policies-and-documents/open-access), Open Access (CC0). Fonts: Barlow and IBM Plex Sans Arabic (SIL Open Font License, in `resources/fonts`). The source code of ExtractorX is under the [MIT License](LICENSE). The Windows app contains PyMuPDF and is distributed under the GNU AGPL 3.0: see [THIRD_PARTY.md](THIRD_PARTY.md).

---

<div align="center">

**[dgitalcode.com](https://www.dgitalcode.com)** builds websites, mobile apps and desktop software. More of our work: [github.com/dgitalcode](https://github.com/dgitalcode)

</div>
