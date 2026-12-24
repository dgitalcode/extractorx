"""Reports written next to the images of each document: TXT, PDF, Excel."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable, List, Optional

import config
from core.extractor import ExtractionSummary
from utils.format_utils import format_duration, format_size, format_timestamp

_SEPARATOR = "=" * 80
_SUBSEPARATOR = "-" * 80


class ReportService:
    """Produce extraction reports in TXT, PDF, XLSX and metadata formats.

    Reports are generated per source document, inside that document's own
    output folder, so every extracted file is fully self-contained.
    """

    def __init__(self, logger: logging.Logger) -> None:
        self._logger = logger

    def generate_all(
        self,
        summary: ExtractionSummary,
        output_dir: Path,
        formats: Optional[Iterable[str]] = None,
    ) -> List[Path]:
        """Generate the selected report formats (default: all) in ``output_dir``.

        Args:
            summary: Statistics scoped to a single source document.
            output_dir: The document's dedicated output folder.
            formats: Subset of {"txt", "pdf", "xlsx", "metadata"}.

        """
        generators = {
            "txt": self.generate_txt,
            "pdf": self.generate_pdf,
            "xlsx": self.generate_xlsx,
            "metadata": self.generate_metadata_xlsx,
        }
        selected = list(formats) if formats is not None else list(generators)

        generated: List[Path] = []
        for name in selected:
            generator = generators.get(name)
            if generator is None:
                self._logger.warning("Unknown report format: %s", name)
                continue
            try:
                path = generator(summary, output_dir)
                if path is not None:
                    generated.append(path)
                    self._logger.info("Report generated: %s", path.name)
            except Exception as exc:
                self._logger.error("Report generation failed (%s): %s",
                                   generator.__name__, exc)
        return generated

    # ----------------------------------------------------------------- TXT

    def generate_txt(self, summary: ExtractionSummary, output_dir: Path) -> Path:
        """Write the plain-text summary report."""
        path = output_dir / config.REPORT_TXT_FILENAME
        breakdown = summary.format_breakdown

        source_name = (
            summary.results[0].source.name if len(summary.results) == 1
            else f"{len(summary.results)} document(s)"
        )
        lines: List[str] = [
            _SEPARATOR,
            f"{config.BRAND} IMAGE EXTRACTION REPORT",
            _SEPARATOR,
            "",
            f"Brand:       {config.BRAND}",
            f"Brand:       {config.BRAND}",
            f"Application: {config.APP_NAME} v{config.APP_VERSION}",
            "",
            "EXTRACTION DETAILS:",
            _SUBSEPARATOR,
            f"Source Document:  {source_name}",
            f"Timestamp:        {format_timestamp(summary.started_at)}",
            f"Processing Time:  {format_duration(summary.processing_time_seconds)}",
            f"Total Data:       {format_size(summary.total_size_bytes)}",
            "",
            "IMAGE STATISTICS:",
            _SUBSEPARATOR,
            f"Total Images Extracted: {summary.total_images}",
            f"Unreadable Pictures:    {summary.skipped_count}",
            f"Duplicates Detected:    {summary.duplicate_count}",
            "",
            "Images by Format:",
        ]
        lines += [
            f"  {fmt:8s}: {count:4d} image(s)"
            for fmt, count in breakdown.items() if count > 0
        ]
        lines += [
            "",
            "SOURCE DOCUMENT:",
            _SUBSEPARATOR,
        ]
        for result in summary.results:
            status = "OK " if result.success else "FAIL"
            lines.append(
                f"  [{status}] {result.source.name} "
                f"({result.total_images} images, "
                f"{result.duplicate_count} duplicates)"
            )
            lines.append(f"         Path:    {result.source.resolve()}")
            if result.success and result.format_breakdown:
                formats = ", ".join(
                    f"{fmt}: {count}"
                    for fmt, count in sorted(result.format_breakdown.items())
                )
                lines.append(f"         Formats: {formats}")
            if result.error:
                lines.append(f"         Error: {result.error}")
        lines += [
            "",
            _SEPARATOR,
            f"Output Folder: {output_dir.resolve()}",
            _SEPARATOR,
            "END OF REPORT",
            _SEPARATOR,
        ]
        path.write_text("\n".join(lines), encoding="utf-8")
        return path

    # ----------------------------------------------------------------- PDF

    def generate_pdf(self, summary: ExtractionSummary, output_dir: Path) -> Path | None:
        """Write a contact sheet: every image with its number, place and size."""
        from services.contact_sheet import write_contact_sheet

        images = [i for r in summary.results for i in r.images if i.saved_path]
        if not images:
            return None
        return write_contact_sheet(
            images, output_dir / config.REPORT_PDF_FILENAME,
            summary.results[0].source.name)

    # ---------------------------------------------------------------- XLSX

    def generate_xlsx(self, summary: ExtractionSummary, output_dir: Path) -> Path | None:
        """Write the structured Excel report (requires openpyxl)."""
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Alignment, Font, PatternFill
        except ImportError:
            self._logger.warning("openpyxl not installed - skipping XLSX report")
            return None

        path = output_dir / config.REPORT_XLSX_FILENAME
        workbook = Workbook()

        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill("solid", fgColor="16201F")
        title_font = Font(bold=True, size=14, color="16201F")

        # --- Summary sheet
        sheet = workbook.active
        sheet.title = "Summary"
        sheet["A1"] = f"{config.BRAND} Extraction Report"
        sheet["A1"].font = title_font
        sheet["A2"] = f"{config.BRAND} — {config.COMPANY_SITE}"
        sheet["A3"] = f"Application: {config.APP_NAME} v{config.APP_VERSION}"

        source_name = (
            summary.results[0].source.name if len(summary.results) == 1
            else f"{len(summary.results)} document(s)"
        )
        rows = [
            ("Source Document", source_name),
            ("Timestamp", format_timestamp(summary.started_at)),
            ("Total Images", summary.total_images),
            ("Duplicates Detected", summary.duplicate_count),
            ("Processing Time", format_duration(summary.processing_time_seconds)),
            ("Total Data", format_size(summary.total_size_bytes)),
        ]
        for offset, (label, value) in enumerate(rows, start=5):
            sheet.cell(row=offset, column=1, value=label).font = Font(bold=True)
            cell = sheet.cell(row=offset, column=2, value=value)
            if isinstance(value, str):
                cell.data_type = "s"
        sheet.column_dimensions["A"].width = 24
        sheet.column_dimensions["B"].width = 40

        # --- Format breakdown sheet
        formats_sheet = workbook.create_sheet("Formats")
        for col, header in enumerate(("Format", "Count"), start=1):
            cell = formats_sheet.cell(row=1, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center")
        for row, (fmt, count) in enumerate(summary.format_breakdown.items(), start=2):
            formats_sheet.cell(row=row, column=1, value=fmt)
            formats_sheet.cell(row=row, column=2, value=count)
        formats_sheet.column_dimensions["A"].width = 14

        # --- Images detail sheet
        images_sheet = workbook.create_sheet("Images")
        headers = ("File", "Format", "Size (bytes)", "SHA-256",
                   "Duplicate", "Source Document")
        for col, header in enumerate(headers, start=1):
            cell = images_sheet.cell(row=1, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
        row = 2
        for result in summary.results:
            for image in result.images:
                images_sheet.cell(
                    row=row, column=1,
                    value=image.saved_path.name if image.saved_path else "(skipped)",
                )
                images_sheet.cell(row=row, column=2, value=image.format_folder)
                images_sheet.cell(row=row, column=3, value=image.size_bytes)
                images_sheet.cell(row=row, column=4, value=image.sha256)
                images_sheet.cell(row=row, column=5,
                                  value="Yes" if image.is_duplicate else "No")
                images_sheet.cell(
                    row=row, column=6, value=image.source_document
                ).data_type = "s"
                row += 1
        for letter, width in (("A", 20), ("B", 10), ("C", 14), ("D", 68),
                              ("E", 10), ("F", 32)):
            images_sheet.column_dimensions[letter].width = width

        workbook.save(path)
        return path

    # ------------------------------------------------------------ metadata

    def generate_metadata_xlsx(
        self, summary: ExtractionSummary, output_dir: Path
    ) -> Path | None:
        """Write ``Image_Metadata.xlsx`` with full per-image metadata."""
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill
        except ImportError:
            self._logger.warning("openpyxl not installed - skipping metadata export")
            return None

        path = output_dir / config.REPORT_METADATA_FILENAME
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Image Metadata"

        sheet["A1"] = f"{config.BRAND} Image Metadata Export"
        sheet["A1"].font = Font(bold=True, size=14, color="16201F")
        sheet["A2"] = (
            f"{config.BRAND} | {config.APP_NAME} v{config.APP_VERSION} | "
            f"{format_timestamp(summary.started_at)}"
        )

        headers = (
            "Source File", "Found On", "Image Name", "Format", "Width", "Height",
            "Size (KB)", "Hash (SHA-256)", "Output Path",
        )
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill("solid", fgColor="16201F")
        for col, header in enumerate(headers, start=1):
            cell = sheet.cell(row=4, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill

        row = 5
        for result in summary.results:
            for image in result.images:
                values = (
                    image.source_document, image.where,
                    image.saved_path.name if image.saved_path else "(skipped)",
                    image.format_folder, image.width, image.height,
                    round(image.size_bytes / 1024, 2), image.sha256,
                    str(image.saved_path or ""),
                )
                for column, value in enumerate(values, start=1):
                    cell = sheet.cell(row=row, column=column, value=value)
                    if isinstance(value, str):
                        cell.data_type = "s"  # a name like "=1+1" is not a formula
                row += 1

        for letter, width in (("A", 30), ("B", 16), ("C", 18), ("D", 9), ("E", 8),
                              ("F", 8), ("G", 10), ("H", 68), ("I", 60)):
            sheet.column_dimensions[letter].width = width

        workbook.save(path)
        return path
