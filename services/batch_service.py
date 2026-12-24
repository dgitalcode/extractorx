"""Runs one or many documents on a background thread."""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Optional, Sequence

import config
from core.extractor import (
    ExtractedImage,
    ExtractionResult,
    ExtractionSummary,
    create_extractor,
)
from services.report_service import ReportService
from utils.hash_utils import DuplicateDetector
from utils.path_utils import ensure_directory


@dataclass(frozen=True)
class BatchCallbacks:
    """Called from the worker thread; the first argument is the file index."""

    on_file_start: Callable[[int], None] = lambda _index: None
    on_image: Callable[[int, ExtractedImage], None] = lambda _index, _image: None
    on_file_done: Callable[[int, ExtractionResult], None] = lambda _i, _r: None
    on_complete: Callable[[ExtractionSummary], None] = lambda _summary: None


class BatchService:
    """Run extraction jobs from a queue on a background worker thread."""

    def __init__(self, logger: logging.Logger) -> None:
        self._logger = logger
        self._worker: Optional[threading.Thread] = None
        self._cancel_event = threading.Event()

    # ------------------------------------------------------------- public

    @property
    def is_running(self) -> bool:
        return self._worker is not None and self._worker.is_alive()

    def start(
        self,
        documents: Sequence[Path],
        output_dir: Path,
        callbacks: BatchCallbacks,
        duplicate_mode: str = "separate",
        report_formats: Optional[Sequence[str]] = None,
        passwords: Optional[Mapping[Path, str]] = None,
    ) -> bool:
        """Queue ``documents`` and start the background worker.

        Args:
            duplicate_mode: "separate", "skip" or "keep".
            report_formats: Report formats to generate (None = all,
                empty sequence = none).
            passwords: Passwords of protected documents. Used once, never
                logged or saved.

        Returns:
            False when a batch is already running or nothing was queued.
        """
        if self.is_running:
            self._logger.warning("Batch already in progress - request ignored")
            return False
        if not documents:
            self._logger.warning("No documents to process")
            return False

        self._cancel_event.clear()
        self._worker = threading.Thread(
            target=self._run,
            args=(
                [Path(d) for d in documents], Path(output_dir), callbacks,
                duplicate_mode, report_formats, dict(passwords or {}),
            ),
            daemon=True,
            name="ExtractorX-BatchWorker",
        )
        self._worker.start()
        return True

    def cancel(self) -> None:
        """Stop after the image that is being read."""
        self._cancel_event.set()
        self._logger.info("Batch cancellation requested")

    def wait(self, seconds: float) -> None:
        """Give the worker time to finish, for example when the window closes."""
        if self._worker is not None:
            self._worker.join(seconds)

    # ------------------------------------------------------------ internals

    def _run(
        self,
        documents: list[Path],
        output_dir: Path,
        callbacks: BatchCallbacks,
        duplicate_mode: str,
        report_formats: Optional[Sequence[str]],
        passwords: Mapping[Path, str],
    ) -> None:
        summary = ExtractionSummary(output_dir=output_dir)
        try:
            self._work(summary, documents, output_dir, callbacks,
                       duplicate_mode, report_formats, passwords)
        except Exception as exc:  # e.g. the output folder cannot be written
            self._logger.exception("Batch stopped: %s", exc)
            for document in documents[len(summary.results):]:
                summary.add(ExtractionResult(source=document, error=str(exc)))
                callbacks.on_file_done(len(summary.results) - 1, summary.results[-1])
        self._logger.info(
            "Batch finished: %d file(s), %d image(s), %d duplicate(s)",
            summary.files_processed, summary.total_images, summary.duplicate_count,
        )
        callbacks.on_complete(summary)

    def _work(
        self, summary: ExtractionSummary, documents: list[Path], output_dir: Path,
        callbacks: BatchCallbacks, duplicate_mode: str,
        report_formats: Optional[Sequence[str]], passwords: Mapping[Path, str],
    ) -> None:
        ensure_directory(output_dir)
        duplicates = DuplicateDetector(config.HASH_ALGORITHM)
        reports = ReportService(self._logger)
        for index, document in enumerate(documents):
            if self._cancel_event.is_set():
                break
            callbacks.on_file_start(index)
            try:
                extractor = create_extractor(
                    document, output_dir, self._logger, duplicates, duplicate_mode,
                    passwords.get(document, ""))
                result = extractor.extract(
                    document,
                    progress_callback=lambda image, i=index: callbacks.on_image(i, image),
                    should_stop=self._cancel_event.is_set,
                )
            except ValueError as exc:
                result = ExtractionResult(source=document, error=str(exc))
            summary.add(result)
            callbacks.on_file_done(index, result)
        # Reports come last, so every image is on screen as early as possible.
        for result in summary.results:
            if result.output_folder is not None and not self._cancel_event.is_set():
                reports.generate_all(
                    ExtractionSummary([result], summary.started_at, result.output_folder),
                    result.output_folder, report_formats)
