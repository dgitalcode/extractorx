# Security

**Documents stay on the computer.** ExtractorX has no network code, no account and no telemetry. The links in Settings open in the browser only when they are clicked.

## Reading files that may be hostile

- Only known extensions are opened.
- A part of an archive above 300 MB is not unpacked.
- Data that Pillow cannot decode as an image is counted and not saved.
- File and folder names are cleaned before use, and nothing is overwritten.
- Text from documents is written to Excel as text, never as a formula.

## What is stored

Pictures and reports are written only by an export, in the folder chosen for it. The log and the history hold file names and folders, never document content. Previews and extracted pictures live in a temporary folder that is removed when the app closes, or by a later start if it was killed.

## Upkeep

PyMuPDF and Pillow read untrusted files, so keep them up to date: `pip install --upgrade -r requirements.txt`.

## Report a problem

Please do not open a public issue. Write to [dgitalcode@gmail.com](mailto:dgitalcode@gmail.com) with the version, the system and the steps.
