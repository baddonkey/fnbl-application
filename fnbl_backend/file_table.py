import os
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Property, QAbstractTableModel, QModelIndex, Qt, Signal, Slot

from fnbl_backend.content import IGNORED_FILES
from fnbl_backend.prompts import BOTH, LOCATIONS, NAMES

FOLDER, OTHER = "Folder", "Other"
SAME_TYPE = {"JPEG": "JPG", "TIFF": "TIF", "HTML": "HTM"}


def _comparable(text: str) -> str:
    """macOS often stores "ü" as "u" and a separate accent, unlike what is typed."""
    return unicodedata.normalize("NFC", text).lower()


@dataclass
class FileItem:
    path: Path
    is_folder: bool = False
    destination: Path | None = None  # folder the file will be moved to
    location: str = ""  # what the user sees for the destination
    note: str = ""  # reason of the LLM, or an error
    failed: bool = False
    hint: str = ""  # direction for the LLM given by the user

    # The naming, independent of the location
    new_name: str = ""
    name_note: str = ""
    name_failed: bool = False
    name_hint: str = ""

    both_hint: str = ""  # for the location, when suggesting both in one step

    @property
    def type(self) -> str:
        """What the user sees and filters by: "PDF", "JPG" ..."""
        if self.is_folder:
            return FOLDER
        suffix = self.path.suffix[1:].upper()
        # the end of "Offer no. 5 for Acme" is not a type
        return SAME_TYPE.get(suffix, suffix) if suffix.isalnum() and len(suffix) <= 8 else OTHER

    @property
    def renamable(self) -> bool:
        return not self.is_folder and self.new_name.strip() not in ("", self.path.name)

    @property
    def movable(self) -> bool:
        return self.destination is not None and self.destination != self.path.parent


class FileTableModel(QAbstractTableModel):

    HEADERS = {
        NAMES: ("Filename", "Type", "Hint for the LLM", "New Filename", "Actions"),
        LOCATIONS: ("Filename", "Type", "Hint for the LLM", "Better Location", "Actions"),
        BOTH: ("Filename", "Type", "Hint for the LLM", "Better Name and Location", "Actions"),
    }
    HINTS = {NAMES: "name_hint", LOCATIONS: "hint", BOTH: "both_hint"}
    COLUMNS = 5

    modeChanged = Signal()
    countChanged = Signal()

    FilenameRole = Qt.ItemDataRole.UserRole + 1
    LocationRole = Qt.ItemDataRole.UserRole + 2
    NoteRole = Qt.ItemDataRole.UserRole + 3
    FailedRole = Qt.ItemDataRole.UserRole + 4
    MovableRole = Qt.ItemDataRole.UserRole + 5
    HintRole = Qt.ItemDataRole.UserRole + 8
    IsFolderRole = Qt.ItemDataRole.UserRole + 9
    NewNameRole = Qt.ItemDataRole.UserRole + 10
    NameNoteRole = Qt.ItemDataRole.UserRole + 11
    NameFailedRole = Qt.ItemDataRole.UserRole + 12
    RenamableRole = Qt.ItemDataRole.UserRole + 13
    TypeRole = Qt.ItemDataRole.UserRole + 14

    def __init__(self, mode: str = LOCATIONS, parent=None):
        super().__init__(parent)
        self._folder: Path | None = None
        self._all: list[FileItem] = []
        self._items: list[FileItem] = []  # those passing the filters; the rows of the table
        self._words: list[str] = []
        self._types: frozenset[str] = frozenset()  # empty for all
        self._mode = mode if mode in self.HEADERS else LOCATIONS

    @Property(str, notify=modeChanged)
    def mode(self) -> str:
        return self._mode

    @Property(int, notify=countChanged)
    def shownCount(self) -> int:
        return len(self._items)

    @Property(int, notify=countChanged)
    def totalCount(self) -> int:
        return len(self._all)

    @Property("QVariantList", notify=countChanged)
    def types(self) -> list[dict]:
        """The types to choose from, also chosen ones which are not in this folder."""
        counts = Counter(item.type for item in self._all)
        names = sorted(counts.keys() | self._types, key=lambda name: (name != FOLDER, name == OTHER, name))
        return [
            {"name": name, "count": counts[name], "chosen": name in self._types} for name in names
        ]

    @Property(bool, notify=countChanged)
    def typesFiltered(self) -> bool:
        return bool(self._types)

    @Slot(str)
    def toggleType(self, name: str):
        self._types = self._types ^ {name}
        self._show(self._all)

    @Slot()
    def showAllTypes(self):
        if self._types:
            self._types = frozenset()
            self._show(self._all)

    @Slot(str)
    def setNameFilter(self, text: str):
        """All words have to be part of the filename."""
        words = _comparable(text).split()
        if words != self._words:
            self._words = words
            self._show(self._all)

    def _show(self, items: list[FileItem]):
        """The files not passing the filters keep their hints and suggestions, but lose the
        selection, so nothing happens to a file which is not visible."""
        self.beginResetModel()
        self._all = items
        self._items = self._filtered(items)
        self.endResetModel()
        self.countChanged.emit()

    def _filtered(self, items: list[FileItem]) -> list[FileItem]:
        return [
            item
            for item in items
            if (not self._types or item.type in self._types)
            and all(word in _comparable(item.path.name) for word in self._words)
        ]

    def _update(self, items: list[FileItem]):
        """Only touch the rows which changed, so the others keep the selection, and the view
        its position."""
        self._all = items
        wanted = self._filtered(items)
        kept = {id(item) for item in wanted}
        for row in reversed(range(len(self._items))):
            if id(self._items[row]) not in kept:
                self.beginRemoveRows(QModelIndex(), row, row)
                del self._items[row]
                self.endRemoveRows()
        for row, item in enumerate(wanted):
            if row < len(self._items) and self._items[row] is item:
                continue
            old = next((r for r in range(row, len(self._items)) if self._items[r] is item), -1)
            if old >= 0:  # renamed, so it belongs to another place now
                self.beginMoveRows(QModelIndex(), old, old, QModelIndex(), row)
                self._items.insert(row, self._items.pop(old))
                self.endMoveRows()
            else:
                self.beginInsertRows(QModelIndex(), row, row)
                self._items.insert(row, item)
                self.endInsertRows()
        self.countChanged.emit()

    def set_mode(self, mode: str):
        """Rows, selection and suggestions of both modes stay as they are."""
        if mode in self.HEADERS and mode != self._mode:
            self._mode = mode
            self.modeChanged.emit()
            self.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, self.COLUMNS - 1)
            if self._items:
                last = self.index(len(self._items) - 1, self.COLUMNS - 1)
                self.dataChanged.emit(self.index(0, 0), last)

    def roleNames(self):
        return super().roleNames() | {
            self.FilenameRole: b"filename",
            self.LocationRole: b"location",
            self.NoteRole: b"note",
            self.FailedRole: b"failed",
            self.MovableRole: b"movable",
            self.HintRole: b"hint",
            self.IsFolderRole: b"isFolder",
            self.NewNameRole: b"newName",
            self.NameNoteRole: b"nameNote",
            self.NameFailedRole: b"nameFailed",
            self.RenamableRole: b"renamable",
            self.TypeRole: b"fileType",
        }

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._items)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else self.COLUMNS

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        item = self._items[index.row()]
        match role:
            case Qt.ItemDataRole.DisplayRole:
                better = item.new_name if self._mode == NAMES else item.location
                return (item.path.name, item.type, self._hint(item), better, "")[index.column()]
            case self.FilenameRole:
                return item.path.name
            case self.LocationRole:
                return item.location
            case self.NoteRole:
                return item.note
            case self.FailedRole:
                return item.failed
            case self.MovableRole:
                return item.movable
            case self.IsFolderRole:
                return item.is_folder
            case self.HintRole:
                return self._hint(item)
            case self.NewNameRole:
                return item.new_name or item.path.name
            case self.NameNoteRole:
                return item.name_note
            case self.NameFailedRole:
                return item.name_failed
            case self.RenamableRole:
                return item.renamable
            case self.TypeRole:
                return item.type
        return None

    def _hint(self, item: FileItem) -> str:
        return getattr(item, self.HINTS[self._mode])

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self.HEADERS[self._mode][section]
        return None

    def item_at(self, row: int) -> FileItem | None:
        return self._items[row] if 0 <= row < len(self._items) else None

    @Slot(int, result=str)
    def filenameAt(self, row: int) -> str:
        item = self.item_at(row)
        return item.path.name if item else ""

    @Slot(int, result=str)
    def pathAt(self, row: int) -> str:
        item = self.item_at(row)
        return str(item.path) if item else ""

    @Slot(int, result=bool)
    def isFolderAt(self, row: int) -> bool:
        item = self.item_at(row)
        return item is not None and item.is_folder

    def row_of(self, path: Path) -> int:
        return next((row for row, item in enumerate(self._items) if item.path == path), -1)

    def set_suggestion(
        self,
        row: int,
        destination: Path | None = None,
        location: str = "",
        note: str = "",
        failed: bool = False,
    ):
        item = self.item_at(row)
        if item is None:
            return
        item.destination, item.location = destination, location
        item.note, item.failed = note, failed
        self._row_changed(row)

    @Slot(int, str)
    def setHint(self, row: int, hint: str):
        item = self.item_at(row)
        if item and self._hint(item) != hint:
            setattr(item, self.HINTS[self._mode], hint)
            self._row_changed(row)

    @Slot(int, int)
    def fillHint(self, source: int, last: int):
        """Copy the hint of a row to all rows up or down to `last`."""
        item = self.item_at(source)
        if item is None:
            return
        for row in range(min(source, last), max(source, last) + 1):
            other = self.item_at(row)
            if other and not (self._mode == NAMES and other.is_folder):
                self.setHint(row, self._hint(item))

    @Slot(int, str)
    def setNewName(self, row: int, name: str):
        """Typed by the user"""
        item = self.item_at(row)
        if item and not item.is_folder and (item.new_name or item.path.name) != name:
            self.set_name(row, name)

    def set_name(self, row: int, name: str = "", note: str = "", failed: bool = False):
        item = self.item_at(row)
        if item:
            item.new_name, item.name_note, item.name_failed = name, note, failed
            self._row_changed(row)

    def renamed(self, old: Path, new: Path, note: str = ""):
        """The row stays at its place and keeps the suggested location."""
        row = self.row_of(old)
        if row >= 0:
            self._items[row].path = new
            self.set_name(row, note=note)
            return
        for item in self._all:  # hidden by the filters
            if item.path == old:
                item.path = new
                item.new_name, item.name_note, item.name_failed = "", note, False

    def _row_changed(self, row: int):
        self.dataChanged.emit(self.index(row, 0), self.index(row, self.COLUMNS - 1))

    def reload(self, folder: Path):
        """List the subfolders and files of a folder, keeping the suggestions of files still there."""
        known = {item.path: item for item in self._all}
        folders, files = set(), []
        with os.scandir(folder) as entries:
            for entry in entries:
                if entry.name.startswith((".", "~$", "$")) or entry.name.lower() in IGNORED_FILES:
                    continue
                if entry.is_dir():
                    if not entry.is_symlink() and not entry.is_junction():
                        folders.add(Path(entry.path))
                elif entry.is_file():
                    files.append(Path(entry.path))

        def by_name(path: Path) -> str:
            return path.name.lower()

        paths = sorted(folders, key=by_name) + sorted(files, key=by_name)
        items = [known.get(path) or FileItem(path, path in folders) for path in paths]
        if folder == self._folder:
            self._update(items)
        else:
            self._folder = folder
            self._show(items)

    def show_files(self, paths: list[Path]):
        """List exactly these files, also of several folders, as far as they exist. Again with
        the same ones, the suggestions and the selection stay."""
        known = {item.path: item for item in self._all}
        paths = sorted(
            {path for path in paths if path.is_file()}, key=lambda path: (path.name.lower(), path)
        )
        items = [known.get(path) or FileItem(path) for path in paths]
        if self._folder is None and self._all:
            self._update(items)
        else:
            self._folder = None
            self._show(items)

    def clear(self):
        self._folder = None
        self._show([])

    def remove(self, row: int):
        self.beginRemoveRows(QModelIndex(), row, row)
        item = self._items.pop(row)
        self._all = [other for other in self._all if other is not item]
        self.endRemoveRows()
        self.countChanged.emit()
