# Use the engine from Python

ExtractorX has no web API. These are the parts a script can use.

## Take the pictures out of one document

```python
import logging
from pathlib import Path
from core.extractor import create_extractor
from utils.hash_utils import DuplicateDetector

document = Path("report.docx")
extractor = create_extractor(document, Path("output"), logging.getLogger(), DuplicateDetector(), "separate")
result = extractor.extract(document)
for image in result.images:
    print(image.where, image.width, image.height, image.saved_path)
```

`result.error` holds a message when the document could not be read. `result.skipped` counts the pictures that could not be decoded.

The last argument says what happens to files that are exactly the same: `separate` (a `DUPLICATES` folder), `skip` or `keep`.

## Many documents

`services.batch_service.BatchService.start(documents, output_dir, callbacks, duplicate_mode)` works in its own thread. `BatchCallbacks` has `on_file_start`, `on_image`, `on_file_done` and `on_complete`; they are called from that thread. `cancel()` stops the work, also inside a document, and `wait(seconds)` waits for it to end.

## Export

`services.export_service.export_images(images, folder, logger, image_format, max_side, as_zip, on_progress, duplicate_mode, report_formats)` takes `original`, `webp`, `jpg` or `png`. A `max_side` of 0 keeps the size; pictures are never enlarged. `report_formats` takes any of `txt`, `pdf`, `xlsx`, `metadata`.
