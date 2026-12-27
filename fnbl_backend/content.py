"""Extracts what the LLM gets to see of a file: an image and/or some text."""

import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium
from PySide6.QtCore import QBuffer, Qt
from PySide6.QtGui import QImage, QImageReader, QPainter
from pypdfium2.raw import FPDF_ERR_PASSWORD

from fnbl_backend.tika_server import tika_server

logger = logging.getLogger(__name__)

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}
PLAIN_SUFFIXES = {".txt", ".md", ".csv", ".log", ".json", ".xml"}
MAX_TEXT = 3000
MAX_FOLDER_FILES = 5000
IGNORED_FILES = {"desktop.ini", "thumbs.db"}
MAX_IMAGE_SIDE = 1200


@dataclass(frozen=True)
class Content:
    text: str = ""
    image: bytes | None = None
    created: str = ""  # YYYYMMDD, from the metadata of the document


def extract_content(path: Path) -> Content:
    if path.is_dir():
        return Content(text=_folder_text(path))

    suffix = path.suffix.lower()

    if suffix == ".pdf":
        return _pdf_content(path)

    if suffix in IMAGE_SUFFIXES:
        return Content(image=_scaled_image(path), created=_exif_date(path))

    if suffix in PLAIN_SUFFIXES:
        with path.open("rb") as file:
            return Content(text=_clean(file.read(MAX_TEXT * 4).decode("utf-8", "replace")))

    return _tika_content(path)


def _folder_text(folder: Path) -> str:
    """Only the names of the files below, evenly picked if there are too many."""
    names = []
    for current, folders, files in os.walk(folder):
        folders[:] = sorted(name for name in folders if not name.startswith((".", "$")))
        parent = Path(current).relative_to(folder)
        names += [
            (parent / name).as_posix()
            for name in sorted(files)
            if not name.startswith((".", "~$")) and name.lower() not in IGNORED_FILES
        ]
        if len(names) > MAX_FOLDER_FILES:
            break

    intro = "This is a whole folder, not a single document. It is moved as a unit."
    if not names:
        return f"{intro} It contains no files."

    fitting = max(1, MAX_TEXT // (sum(map(len, names)) // len(names) + 3))
    step = -(-len(names) // fitting)
    picked = "\n".join(f"- {name}" for name in names[::step])
    more = "a selection of " if step > 1 else ""
    return f"{intro} The names of {more}its files:\n{picked}"[: MAX_TEXT + 500]


def _pdf_content(path: Path) -> Content:
    """First page as an image, plus the text layer when there is one."""
    try:
        document = pdfium.PdfDocument(path)
    except pdfium.PdfiumError as error:
        if error.err_code == FPDF_ERR_PASSWORD:
            raise ValueError("The PDF is password protected") from error
        raise ValueError("The file is empty or damaged") from error

    try:
        if len(document) == 0:
            raise ValueError("The document contains no pages")
        document.init_forms()  # to see what was filled in
        page = document[0]
        bitmap = page.render(scale=MAX_IMAGE_SIDE / max(page.get_size()), rev_byteorder=True, prefer_bgrx=True)
        image = QImage(bitmap.buffer, bitmap.width, bitmap.height, bitmap.stride, QImage.Format.Format_RGBX8888)
        # PDFium marks hyphens at the end of a line this way
        text = re.sub("[\ufffe\x02]\\s*", "", page.get_textpage().get_text_range())
        created = _date(document.get_metadata_value("CreationDate") or "")
        return Content(_clean(text), _png(image), created)
    except pdfium.PdfiumError as error:
        raise ValueError("The file is empty or damaged") from error
    finally:
        document.close()  # an open file cannot be moved


def _scaled_image(path: Path) -> bytes:
    QImageReader.setAllocationLimit(1024)  # MB, for large scans
    reader = QImageReader(str(path))
    reader.setDecideFormatFromContent(True)
    reader.setAutoTransform(True)  # photos taken upright
    size = reader.size()
    if max(size.width(), size.height()) > MAX_IMAGE_SIDE:  # never enlarge images
        size.scale(MAX_IMAGE_SIDE, MAX_IMAGE_SIDE, Qt.AspectRatioMode.KeepAspectRatio)
        reader.setScaledSize(size)
    image = reader.read()
    if image.isNull():
        raise ValueError("The file is empty or damaged")

    if image.hasAlphaChannel():
        opaque = QImage(image.size(), QImage.Format.Format_RGB32)
        opaque.fill(Qt.GlobalColor.white)
        painter = QPainter(opaque)
        painter.drawImage(0, 0, image)
        painter.end()
        image = opaque
    return _png(image)


def _png(image: QImage) -> bytes:
    buffer = QBuffer()
    buffer.open(QBuffer.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(buffer.data())


def _tika_content(path: Path) -> Content:
    """Office documents, mails etc. Without Tika/Java the filename has to do."""
    try:
        parsed = tika_server.parse(path)
        created = (parsed.get("metadata") or {}).get("dcterms:created") or ""
        if isinstance(created, list):
            created = created[0]
        return Content(_clean(parsed.get("content") or ""), created=_date(created))
    except Exception as error:
        logger.warning("Tika could not read %s: %s", path, error)
        return Content()


def _date(text: str) -> str:
    """YYYYMMDD of dates like D:20240131..., 2024-01-31T... or 2024:01:31 ..."""
    match = re.search(r"((?:19|20)\d\d)[-:]?(0[1-9]|1[0-2])[-:]?(0[1-9]|[12]\d|3[01])", text)
    return "".join(match.groups()) if match else ""


def _exif_date(path: Path) -> str:
    """The oldest date in the EXIF header, where dates are plain text."""
    with path.open("rb") as file:
        header = file.read(128 * 1024)
    found = re.findall(rb"(?:19|20)\d\d:\d\d:\d\d \d\d:\d\d:\d\d", header)
    return _date(min(found).decode()) if found else ""


def _clean(text: str) -> str:
    return " ".join(text.split())[:MAX_TEXT]
