"""Extracts what the LLM gets to see of a file: an image and/or some text."""

import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf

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

    if suffix == ".pdf" or suffix in IMAGE_SUFFIXES:
        return _render(path)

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


def _render(path: Path) -> Content:
    """First page as an image, plus the text layer when there is one."""
    try:
        document = pymupdf.open(path)
    except pymupdf.FileDataError as error:
        raise ValueError("The file is empty or damaged") from error

    with document:
        if document.needs_pass:
            raise ValueError("The PDF is password protected")
        if len(document) == 0:
            raise ValueError("The document contains no pages")

        page = document[0]
        zoom = MAX_IMAGE_SIDE / max(page.rect.width, page.rect.height)
        if path.suffix.lower() in IMAGE_SUFFIXES:
            zoom = min(zoom, 1)  # never enlarge images

        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        if path.suffix.lower() in IMAGE_SUFFIXES:
            created = _exif_date(path)
        else:
            created = _date((document.metadata or {}).get("creationDate") or "")
        return Content(_clean(page.get_text()), pixmap.tobytes("png"), created)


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
