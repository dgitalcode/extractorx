# Architecture

```text
gui/qml/      what is seen (Qt Quick)
gui/          studio.py: the one object the interface talks to; models.py: documents and pictures as lists
services/     batch, export, contact sheet, reports, settings, history, log, right-click menu, single window
core/         extractor.py: takes pictures out; image_utils.py: formats; analysis.py: colors and repeats;
              text.py: words inside pictures
utils/        paths, hashes, number formats
```

Imports only go down this list. `core/` has no interface code, so it can be used from a script.

## From a document to the table

1. `Studio.addUrls` keeps the supported files and starts `BatchService`, which works in its own thread.
2. `create_extractor` chooses the reader. Office, OpenDocument, EPUB and CBZ files are ZIP archives; EML goes through the Python e-mail parser; PDF goes through PyMuPDF; old .doc and .ppt files are searched for image signatures.
3. Each reader yields `Payload(data, where)`. `BaseExtractor` checks that it is an image, hashes it and writes it.
4. `core.analysis.describe` makes the preview, the main colors, the color families and a 256-bit fingerprint, still in the worker thread.
5. `find_twin` compares the fingerprint with the pictures already found.
6. A Qt signal brings the result to the main thread, and `Sheet` adds the frame.
7. A second thread reads the words of each picture afterwards, so it never delays the table.

The extracted pictures are in a temporary folder until then. `services.export_service` is the only code that writes pictures and reports in a folder of the user.

## Rules

- Worker threads never touch the interface; they only emit signals.
- Every animation length goes through `Theme.ms()`. Set `Theme.tempo` to 0 for no motion.
- Colors and fonts live in `Theme.qml` only.
- A new language is one more file in `resources/languages/`; a test checks that all files have the same keys.
