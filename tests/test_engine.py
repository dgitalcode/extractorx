from __future__ import annotations

import io
import json
import threading
import zipfile
from pathlib import Path

import fitz
import pytest
from openpyxl import load_workbook
from PIL import Image

import config
from conftest import data, picture
from core.analysis import colour_family, describe, looks_same
from core.extractor import create_extractor, supported_extensions
from services.batch_service import BatchCallbacks, BatchService
from services.export_service import export_images

OLE = b"\xd0\xcf\x11\xe0" + b"\0" * 508


def run(path: Path, log, out=None, **options):
    out = out or path.parent / "out"
    return create_extractor(path, out, log, **options).extract(path)


def archive(path: Path, parts: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        for name, content in parts.items():
            z.writestr(name, content)
    return path


@pytest.mark.parametrize("name, folder", [
    ("a.docx", "word/media"), ("a.pptx", "ppt/media"), ("a.xlsx", "xl/media"),
    ("a.docm", "word/media"), ("a.ppsx", "ppt/media"), ("a.xlsm", "xl/media"),
    ("a.odt", "Pictures"), ("a.odp", "Pictures"), ("a.ods", "Pictures"),
    ("a.epub", "OEBPS/images"), ("a.cbz", "chapter 1")])
def test_every_archive_format(tmp_path, log, name, folder):
    svg = b'<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg"/>'
    parts = {f"{folder}/image{i}.{f.lower()}": data(picture(i), f)
             for i, f in ((1, "PNG"), (2, "GIF"), (3, "WEBP"), (4, "TIFF"), (5, "BMP"))}
    parts |= {f"{folder}/image10.jpg": data(picture(10), "JPEG"), f"{folder}/draw.svg": svg}
    result = run(archive(tmp_path / name, parts), log)
    found = {i.format_folder for i in result.images}
    expected = {"PNG", "GIF", "WEBP", "JPG", "SVG"} | (
        set() if name.endswith(("epub", "cbz")) else {"TIFF", "BMP"})
    assert result.success and found == expected and result.skipped == 0
    for image in result.images:
        assert image.saved_path.read_bytes() in parts.values()


def test_slides_are_named_and_ordered(tmp_path, log):
    rel = lambda n: f'<Relationship Target="../media/image{n}.png"/>'
    path = archive(tmp_path / "deck.pptx", {
        **{f"ppt/media/image{i}.png": data(picture(i)) for i in (1, 2, 3)},
        "ppt/slides/slide1.xml": "", "ppt/slides/slide2.xml": "",
        "ppt/slides/_rels/slide1.xml.rels": rel(2),
        "ppt/slides/_rels/slide2.xml.rels": rel(1) + rel(2)})
    assert [i.where for i in run(path, log).images] == ["Slide 1, 2", "Slide 2", ""]


def test_pdf_pages_transparency_and_repeats(tmp_path, log):
    ring = Image.new("RGBA", (200, 200), (255, 0, 0, 0))
    ring.paste((200, 20, 20, 255), (50, 50, 150, 150))
    photo = data(picture(1), "JPEG")
    with fitz.open() as pdf:
        for _ in range(3):
            pdf.new_page()
        xref = pdf[0].insert_image(fitz.Rect(0, 0, 100, 100), stream=photo)
        pdf[2].insert_image(fitz.Rect(0, 0, 100, 100), xref=xref)
        pdf[1].insert_image(fitz.Rect(0, 0, 100, 100), stream=data(ring))
        pdf.save(tmp_path / "a.pdf")
    images = run(tmp_path / "a.pdf", log).images
    assert [i.where for i in images] == ["Page 1, 3", "Page 2"]
    assert images[0].saved_path.read_bytes() == photo
    with Image.open(images[1].saved_path) as img:  # the see-through part survives
        assert img.mode == "RGBA" and img.getpixel((5, 5))[3] == 0
        assert img.getpixel((100, 100))[3] == 255


def test_legacy_doc_keeps_jpeg_with_thumbnail_whole(tmp_path, log):
    exif = Image.Exif()
    thumb = data(picture(9, (80, 60)), "JPEG")
    exif[0x010E] = "x"
    jpeg = data(picture(1), "JPEG", exif=exif)
    # A segment that holds a complete small JPEG, as cameras write it.
    jpeg = jpeg[:2] + b"\xff\xe5" + (len(thumb) + 2).to_bytes(2, "big") + thumb + jpeg[2:]
    progressive = data(picture(2), "JPEG", progressive=True)
    png, gif = data(picture(3)), data(picture(4), "GIF")
    path = tmp_path / "old.doc"
    path.write_bytes(OLE + b"junk\xff\xd8\xffjunk".join([jpeg, progressive, png, gif]) + b"end")
    saved = [i.saved_path.read_bytes() for i in run(path, log).images]
    assert saved == [jpeg, progressive, png, gif]


@pytest.mark.parametrize("name", ["bad.docx", "bad.pdf", "bad.doc", "bad.pptx", "bad.epub"])
def test_damaged_file_gives_a_message_and_no_folder(tmp_path, log, name):
    (tmp_path / name).write_bytes(b"not a document")
    result = run(tmp_path / name, log)
    assert not result.success and name in result.error
    assert not (tmp_path / "out" / "bad").exists()


def test_password_pdf(tmp_path, log):
    with fitz.open() as pdf:
        pdf.new_page()
        pdf.save(tmp_path / "s.pdf", encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="y")
    for wrong in ("", "nope"):
        result = run(tmp_path / "s.pdf", log, password=wrong)
        assert result.locked and "password" in result.error
    assert run(tmp_path / "s.pdf", log, password="x").success


def test_email_pictures(tmp_path, log):
    from email.message import EmailMessage
    message = EmailMessage()
    message["Subject"] = "Photos"
    message.set_content("See attached")
    photo, logo = data(picture(1), "JPEG"), data(picture(2))
    message.add_attachment(photo, maintype="image", subtype="jpeg", filename="photo.jpg")
    message.add_attachment(logo, maintype="image", subtype="png", filename="logo.png")
    message.add_attachment(b"text", maintype="application", subtype="zip", filename="x.zip")
    (tmp_path / "a.eml").write_bytes(message.as_bytes())
    assert [i.saved_path.read_bytes() for i in run(tmp_path / "a.eml", log).images] == [photo, logo]


def test_config_lists_every_format_the_engine_reads():
    assert set(config.SUPPORTED_DOC_EXTENSIONS) == set(supported_extensions())


def test_unreadable_picture_is_counted_and_empty_document_leaves_no_folder(tmp_path, log):
    result = run(archive(tmp_path / "a.docx", {"word/media/x.png": b"broken"}), log)
    assert result.success and result.skipped == 1 and result.output_folder is None


@pytest.mark.parametrize("mode, saved", [("separate", "DUPLICATES"), ("skip", None), ("keep", "PNG")])
def test_duplicate_modes(tmp_path, log, mode, saved):
    png = data(picture(1))
    path = archive(tmp_path / "a.docx", {"word/media/1.png": png, "word/media/2.png": png})
    twin = run(path, log, duplicate_mode=mode).images[1]
    assert twin.is_duplicate
    assert (twin.saved_path.parent.name if twin.saved_path else None) == saved


def look(img, tmp_path, name, **options):
    file = tmp_path / f"{name}.jpg"
    file.write_bytes(data(img, "JPEG", **options))
    return describe(file, tmp_path, f"p{name}")


def test_similar_images(tmp_path):
    looks = [look(picture(i), tmp_path, i) for i in range(30)]
    assert not any(looks_same(a, b) for i, a in enumerate(looks) for b in looks[:i])
    for i in range(30):
        small = look(picture(i, (160, 120)), tmp_path, f"s{i}", quality=45)
        assert looks_same(looks[i], small), i


def test_flat_images_never_match(tmp_path):
    a = look(Image.new("RGB", (200, 200), "white"), tmp_path, "a")
    b = look(Image.new("RGB", (200, 200), "#fafafa"), tmp_path, "b")
    assert not looks_same(a, b)


@pytest.mark.parametrize("rgb, family", [
    ((220, 30, 30), "red"), ((250, 140, 20), "orange"), ((250, 220, 30), "yellow"),
    ((30, 150, 60), "green"), ((20, 170, 170), "teal"), ((30, 60, 200), "blue"),
    ((130, 50, 190), "purple"), ((240, 120, 180), "pink"), ((110, 70, 35), "brown"),
    ((255, 255, 255), "white"), ((128, 128, 128), "grey"), ((5, 5, 5), "black")])
def test_colour_family(rgb, family):
    assert colour_family(*rgb) == family


@pytest.fixture
def three(tmp_path, log):
    path = archive(tmp_path / "Spring Catalog.docx", {
        "word/media/1.png": data(picture(1, (1200, 900))),
        "word/media/2.png": data(picture(2, (300, 200), "RGBA")),
        "word/media/3.svg": b"<svg xmlns='http://www.w3.org/2000/svg'/>"})
    return run(path, log).images


def test_export_converts_and_resizes(three, tmp_path, log):
    done = export_images(three, tmp_path / "web", log, "webp", 600)
    files = sorted((tmp_path / "web").iterdir())
    assert [f.name for f in files] == [
        "Spring_Catalog-001.webp", "Spring_Catalog-002.webp", "Spring_Catalog-003.svg"]
    assert Image.open(files[0]).size == (600, 450) and Image.open(files[1]).size == (300, 200)
    assert done.count == 3 and done.bytes_after < done.bytes_before
    export_images(three, tmp_path / "web", log, "webp", 600)
    assert len(list((tmp_path / "web").iterdir())) == 6  # never overwrites


def test_export_zip_and_missing_file(three, tmp_path, log):
    three[1].saved_path.unlink()
    done = export_images(three, tmp_path / "z", log, "jpg", as_zip=True)
    assert (done.count, done.failed) == (2, 1)
    with zipfile.ZipFile(done.target) as z:
        assert z.testzip() is None and len(z.namelist()) == 2


def batch(documents, out, log, cancel_after=None, **options):
    service, done, seen = BatchService(log), threading.Event(), []

    def on_image(index, image):
        seen.append((index, image))
        if len(seen) == cancel_after:
            service.cancel()

    box = []
    service.start(documents, out, BatchCallbacks(
        on_image=on_image, on_complete=lambda s: (box.append(s), done.set())), **options)
    assert done.wait(30)
    return box[0], seen


def test_reports_and_formula_names(tmp_path, log):
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication([])
    documents = [
        archive(tmp_path / "=1+1.docx", {"word/media/1.png": data(picture(1))}),
        archive(tmp_path / "كتالوج.docx", {"word/media/1.png": data(picture(1))}),
        tmp_path / "gone.pdf"]
    summary, seen = batch(documents, tmp_path / "out", log)
    assert (summary.files_processed, summary.files_failed, len(seen)) == (2, 1, 2)
    assert summary.duplicate_count == 1  # found across documents
    assert not [f for f in (tmp_path / "out").rglob("*.*") if f.suffix != ".png"]

    images, reports = [image for _, image in seen], ("txt", "pdf", "xlsx", "metadata")
    names = {"Extraction_Report.txt", "Contact_Sheet.pdf", "Excel_Report.xlsx", "Metadata.xlsx"}
    folder = tmp_path / "export"
    done = export_images(images, folder, log, "webp", 100, duplicate_mode="separate",
                         report_formats=reports)
    assert names < {f.name for f in folder.iterdir()} and done.count == 2
    with fitz.open(folder / "Contact_Sheet.pdf") as pdf:
        assert pdf.page_count == 1 and len(pdf[0].get_images()) == 2
    sheet = load_workbook(folder / "Metadata.xlsx").active
    assert sheet["A5"].value == "=1+1.docx" and sheet["A5"].data_type == "s"
    cells = [c for row in load_workbook(folder / "Excel_Report.xlsx")["Images"].iter_rows() for c in row]
    assert any(str(c.value).startswith("=1+1") for c in cells) and not [c for c in cells if c.data_type == "f"]
    # The reports describe the exported files, not the originals.
    assert (sheet["D5"].value, sheet["E5"].value) == ("WEBP", 100)
    assert sheet["I6"].value.startswith("DUPLICATES/")
    assert "2 documents" in (folder / "Extraction_Report.txt").read_text(encoding="utf-8")

    first = (folder / "Metadata.xlsx").read_bytes()
    export_images(images, folder, log, report_formats=["metadata"])
    assert (folder / "Metadata.xlsx").read_bytes() == first and (folder / "Metadata_1.xlsx").is_file()

    packed = export_images(images, tmp_path / "zip", log, as_zip=True, report_formats=reports)
    with zipfile.ZipFile(packed.target) as z:
        assert names < set(z.namelist()) and len(z.namelist()) == 6
    assert app is not None


def test_cancel_stops_inside_a_document(tmp_path, log):
    path = archive(tmp_path / "a.docx", {f"word/media/{i}.png": data(picture(i)) for i in range(9)})
    summary, seen = batch([path, path], tmp_path / "out", log, cancel_after=3)
    assert len(seen) == 3 and len(summary.results) == 1 and summary.results[0].cancelled


def test_unwritable_output_is_reported(tmp_path, log):
    (tmp_path / "file").write_text("x")
    summary, _ = batch([tmp_path / "a.docx"], tmp_path / "file" / "out", log)
    assert summary.files_failed == 1


def test_languages_have_the_same_keys():
    folder = Path(__file__).parent.parent / "resources/languages"
    keys = {f.stem: set(json.loads(f.read_text(encoding="utf-8"))) for f in folder.glob("*.json")}
    assert all(k == keys["en"] for k in keys.values())
