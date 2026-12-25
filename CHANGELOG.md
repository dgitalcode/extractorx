# Changelog

All notable changes to **D-GITALCODE ExtractorX** are documented in this file.

Format based on [Keep a Changelog](https://keepachangelog.com/).

---

## [3.2.0] - 2026-12-25

### Changed

- Opening a document no longer writes anything in your folders. Pictures are saved only when you choose **Export**
- "Identical files" and "Reports" in Settings now apply to the export. Reports are off until you choose them
- Reports describe the exported files and no longer contain the full paths of your computer
- "Save extracted images in" is the folder that the export window opens first
- History lists your exports
- A click on a document in the list opens the folder where it is

### Fixed

- Closing the window while an export is running no longer cuts it short
- A document whose name starts with "=" is written as text, not as a formula, in every Excel report

---

## [3.1.0] - 2026-12-24

### Added

- Search finds the words inside pictures, in Latin and Arabic script, and you can copy them. This uses the text recognition built into Windows: no internet, no download. The languages it reads are the ones installed in Windows
- "Extract pictures" in the Windows right-click menu for documents and folders. It is off until you turn it on in Settings
- Spanish, Portuguese, German and Italian. The first start uses the language of Windows
- Opening more files adds them to the window that is already open
- A package for the Microsoft Store (`packaging/build_store.py`). It starts in 2 to 3 seconds
- Password-protected PDF files open after you type the password in the list. It is never saved
- "Hide small" removes icons, bullets and small logos from the table and from the export
- Copy a picture with `Ctrl+C` or the button, and paste it in another program
- Privacy policy (`PRIVACY.md`) and the licenses of the libraries (`THIRD_PARTY.md`), also inside the Windows app
- More files: DOCM, DOTX, PPTM, PPSX, POTX, PPS, XLSM, ODS, ODG, CBZ and saved e-mail (EML)

### Fixed

- Red marks and icons were drawn over the rest of the window while scrolling
- Color filters could disappear under the buttons beside them when the window is narrow or the details are open
- "New sheet" could stop halfway when a preview was still loading

---

## [3.0.0] - 2026-12-23

### Added

- New interface in Qt Quick: a light table where pictures arrive as frames of film. Light and darkroom themes, keyboard control, true right-to-left Arabic
- Excel, OpenDocument and EPUB files; SVG pictures
- The page or slide of every picture
- Repeats are found even when resized or compressed again, and the largest version is named
- Search by color, and a loupe
- Export of chosen pictures: Original, WebP, JPG or PNG, a maximum size, a folder or one ZIP
- Contact sheet PDF with film strips
- Tests for the engine and for the interface
- An icon of its own

### Changed

- "Stop" now also stops inside a long document, and keeps what was found
- The Windows app keeps settings and logs in the user's own app data folder, and pictures in Pictures
- Clear messages for damaged files and for files with a password

### Fixed

- PDF pictures with transparency lost it
- JPEG pictures with a thumbnail were cut short in old .doc and .ppt files
- Empty folders were left behind for documents without pictures
- File names that Windows reserves, and very long names
- Cells that Excel would have read as formulas in the reports

### Removed

- CustomTkinter, tkinterdnd2, ReportLab and python-docx are no longer needed to run the app

---

## [2.0.1] — 2026-06-14

### Changed

- Updated README and portfolio docs with official website: [d-gitalcodema.vercel.app](https://d-gitalcodema.vercel.app/)
- `COMPANY_SITE` in `config.py` aligned with live D-GITALCODE platform URL

---

## [2.0.0] — 2026-06-14

### Added

- Multi-format extraction: DOCX, DOC, PPTX, PPT, PDF
- Layered architecture: GUI → Services → Core → Utils
- Batch processing with threaded worker and cancellation
- SHA-256 duplicate detection with three handling modes
- Per-document output folders with lazy format subdirectories
- Reports: TXT, PDF, Excel, metadata XLSX
- Dashboard with format distribution chart
- Reports gallery with searchable thumbnails
- Extraction history with one-click folder reopen
- Settings persistence (`settings.json`)
- Multilingual UI: EN, FR, AR
- Dark / light themes
- Windows EXE build script (`build_exe.bat`)
- Product documentation suite (`docs/`)

### Changed

- Rebranded from Document Media Extractor Pro to **D-GITALCODE ExtractorX**
- Repository target: [github.com/dgitalcode/extractorx](https://github.com/dgitalcode/extractorx)
- Output folder naming: `Extracted_Images_ExtractorX`
- Company branding: D-GITALCODE

### Documentation

- Complete README rewrite
- Added `docs/ARCHITECTURE.md`, `docs/SETUP.md`, `docs/API.md`, `docs/SECURITY.md`
- Portfolio screenshots in `docs/screenshots/`

---

## [1.x] — Legacy

Earlier versions were distributed as **D-GITALCODE Document Media Extractor Pro**.

---

<p align="center">
  <strong>D-GITALCODE</strong> — <a href="https://www.dgitalcode.com">dgitalcode.com</a>
</p>
