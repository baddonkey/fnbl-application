import os
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Property, QAbstractTableModel, QModelIndex, Qt, Signal, Slot

from fnbl_backend.content import IGNORED_FILES
from fnbl_backend.mover import kept_folder
from fnbl_backend.prompts import LOCATIONS, NAMES


@dataclass
class FileItem:
    path: Path
    is_folder: bool = False
    destination: Path | None = None  # folder the file will be moved to
    location: str = ""  # what the user sees for the destination
    note: str = ""  # reason of the LLM, or an error
    failed: bool = False
    hint: str = ""  # direction for the LLM given by the user
    keep_folder: bool = False  # recreate the folder of the file below the destination

    # The naming, independent of the location
    new_name: str = ""
    name_note: str = ""
    name_failed: bool = False
    name_hint: str = ""

    @property
    def renamable(self) -> bool:
        return not self.is_folder and self.new_name.strip() not in ("", self.path.name)

    @property
    def can_keep_folder(self) -> bool:
        # a folder keeps its name anyway
        return not self.is_folder and self.destination is not None and bool(kept_folder(self.path, self.destination))

    @property
    def subfolder(self) -> str:
        if self.keep_folder and self.can_keep_folder:
            return kept_folder(self.path, self.destination)
        return ""

    @property
    def full_location(self) -> str:
        return f"{self.location}/{self.subfolder}" if self.subfolder else self.location

    @property
    def movable(self) -> bool:
        # with its folder kept, the file may already be in the right place
        return self.destination is not None and self.destination / self.subfolder != self.path.parent


class FileTableModel(QAbstractTableModel):

    HEADERS = {
        NAMES: ("Filename", "Hint for the LLM", "New Filename", "Actions"),
        LOCATIONS: ("Filename", "Hint for the LLM", "Better Location", "Actions"),
    }
    COLUMNS = 4

    modeChanged = Signal()

    FilenameRole = Qt.ItemDataRole.UserRole + 1
    LocationRole = Qt.ItemDataRole.UserRole + 2
    NoteRole = Qt.ItemDataRole.UserRole + 3
    FailedRole = Qt.ItemDataRole.UserRole + 4
    MovableRole = Qt.ItemDataRole.UserRole + 5
    KeepFolderRole = Qt.ItemDataRole.UserRole + 6
    CanKeepFolderRole = Qt.ItemDataRole.UserRole + 7
    HintRole = Qt.ItemDataRole.UserRole + 8
    IsFolderRole = Qt.ItemDataRole.UserRole + 9
    NewNameRole = Qt.ItemDataRole.UserRole + 10
    NameNoteRole = Qt.ItemDataRole.UserRole + 11
    NameFailedRole = Qt.ItemDataRole.UserRole + 12
    RenamableRole = Qt.ItemDataRole.UserRole + 13

    def __init__(self, mode: str = LOCATIONS, parent=None):
        super().__init__(parent)
        self._items: list[FileItem] = []
        self._mode = mode if mode in self.HEADERS else LOCATIONS

    @Property(str, notify=modeChanged)
    def mode(self) -> str:
        return self._mode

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
            self.KeepFolderRole: b"keepFolder",
            self.CanKeepFolderRole: b"canKeepFolder",
            self.HintRole: b"hint",
            self.IsFolderRole: b"isFolder",
            self.NewNameRole: b"newName",
            self.NameNoteRole: b"nameNote",
            self.NameFailedRole: b"nameFailed",
            self.RenamableRole: b"renamable",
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
                better = item.new_name if self._mode == NAMES else item.full_location
                return (item.path.name, self._hint(item), better, "")[index.column()]
            case self.FilenameRole:
                return item.path.name
            case self.LocationRole:
                return item.full_location
            case self.NoteRole:
                return item.note
            case self.FailedRole:
                return item.failed
            case self.MovableRole:
                return item.movable
            case self.KeepFolderRole:
                return item.keep_folder
            case self.CanKeepFolderRole:
                return item.can_keep_folder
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
        return None

    def _hint(self, item: FileItem) -> str:
        return item.name_hint if self._mode == NAMES else item.hint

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
            if self._mode == NAMES:
                item.name_hint = hint
            else:
                item.hint = hint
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

    def set_keep_folder(self, row: int, keep: bool):
        item = self.item_at(row)
        if item:
            item.keep_folder = keep
            self._row_changed(row)

    def _row_changed(self, row: int):
        self.dataChanged.emit(self.index(row, 0), self.index(row, self.COLUMNS - 1))

    def reload(self, folder: Path):
        """List the subfolders and files of a folder, keeping the suggestions of files still there."""
        known = {item.path: item for item in self._items}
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
        self.beginResetModel()
        self._items = [known.get(path) or FileItem(path, path in folders) for path in paths]
        self.endResetModel()

    def clear(self):
        self.beginResetModel()
        self._items = []
        self.endResetModel()

    def remove(self, row: int):
        self.beginRemoveRows(QModelIndex(), row, row)
        del self._items[row]
        self.endRemoveRows()
