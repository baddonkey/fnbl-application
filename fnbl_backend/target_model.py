from dataclasses import replace
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt, QUrl, Signal, Slot, Property

from fnbl_backend.settings import Settings
from fnbl_backend.structure import Target
from fnbl_backend.structure_cache import StructureCache


class TargetModel(QAbstractListModel):
    """The editable list of targets. Every change is saved immediately."""

    countChanged = Signal()
    added = Signal(object)  # Target

    NameRole = Qt.ItemDataRole.UserRole + 1
    PathRole = Qt.ItemDataRole.UserRole + 2
    DescriptionRole = Qt.ItemDataRole.UserRole + 3
    AvailableRole = Qt.ItemDataRole.UserRole + 4
    StructureRole = Qt.ItemDataRole.UserRole + 5
    ErrorRole = Qt.ItemDataRole.UserRole + 6
    LevelsRole = Qt.ItemDataRole.UserRole + 7

    def __init__(self, settings: Settings, cache: StructureCache, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._targets = settings.targets
        self._errors: dict[Path, str] = {}
        self.cache = cache
        settings.settingsChanged.connect(self._update_blacklist)

    @property
    def targets(self) -> list[Target]:
        return list(self._targets)

    @Property(int, notify=countChanged)
    def count(self) -> int:
        return len(self._targets)

    def roleNames(self):
        return {
            self.NameRole: b"name",
            self.PathRole: b"path",
            self.DescriptionRole: b"description",
            self.AvailableRole: b"available",
            self.StructureRole: b"structure",
            self.ErrorRole: b"error",
            self.LevelsRole: b"levels",
        }

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._targets)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        target = self._targets[index.row()]
        match role:
            case self.NameRole:
                return target.name
            case self.PathRole:
                return str(target.path)
            case self.DescriptionRole:
                return target.description
            case self.AvailableRole:
                return target.path.is_dir()
            case self.StructureRole:
                return self._describe(target)
            case self.LevelsRole:
                return target.levels
            case self.ErrorRole:
                return self._errors.get(target.path, "")
        return None

    @Slot()
    def _update_blacklist(self):
        blacklist = self._settings.blacklist
        if any(target.blacklist != blacklist for target in self._targets):
            self._targets = [replace(target, blacklist=blacklist) for target in self._targets]
            # the number of used folders
            self.dataChanged.emit(self.index(0), self.index(len(self._targets) - 1))

    def _describe(self, target: Target) -> str:
        structure = self.cache.get(target.path)
        if structure is None:
            return "Folders not read yet"
        scanned = datetime.fromisoformat(structure.scanned)
        total = len(structure.folders)
        used = sum(map(target.offers, structure.folders))
        count = f"{total}" if used == total else f"{used} of {total}"
        text = f"{count} subfolders used, read on {scanned:%Y-%m-%d %H:%M}"
        if structure.unreadable:
            text += f", {structure.unreadable} not readable"
        return text

    def structure_changed(self, target: Target, error: str = ""):
        """Call after refreshing the structure of a target, or failing to."""
        self._errors[target.path] = error
        for row, other in enumerate(self._targets):
            if other.path == target.path:
                self.dataChanged.emit(self.index(row), self.index(row))

    @Slot(QUrl)
    def add(self, folder_url: QUrl):
        path = Path(folder_url.toLocalFile())
        if not path.is_dir() or any(target.path == path for target in self._targets):
            return

        row = len(self._targets)
        self.beginInsertRows(QModelIndex(), row, row)
        name = self._unique_name(path.name or str(path), row)
        self._targets.append(Target(name, path, blacklist=self._settings.blacklist))
        self.endInsertRows()
        self._changed()
        self.added.emit(self._targets[row])

    @Slot(int)
    def remove(self, row: int):
        self.beginRemoveRows(QModelIndex(), row, row)
        target = self._targets.pop(row)
        self.endRemoveRows()
        self.cache.forget(target.path)
        self._changed()

    @Slot(int, str, str)
    def edit(self, row: int, name: str, description: str):
        if not 0 <= row < len(self._targets):
            return
        old = self._targets[row]
        new = replace(
            old,
            name=self._unique_name(name.strip() or old.name, row),
            description=" ".join(description.split()),
        )
        if new != old:
            self._targets[row] = new
            self._changed()
        # also when unchanged, to reset a rejected input
        self.dataChanged.emit(self.index(row), self.index(row))

    @Slot(int, int)
    def setLevels(self, row: int, levels: int):
        """How many levels of subfolders the LLM gets, 0 for all."""
        if 0 <= row < len(self._targets) and levels >= 0 and self._targets[row].levels != levels:
            self._targets[row] = replace(self._targets[row], levels=levels)
            self._changed()
            self.dataChanged.emit(self.index(row), self.index(row))

    def _unique_name(self, name: str, row: int) -> str:
        """Names prefix the folders shown to the LLM and have to be unambiguous."""
        name = " ".join(name.replace("/", " ").replace("\\", " ").split()) or "Target"
        others = {t.name.lower() for i, t in enumerate(self._targets) if i != row}
        candidate = name
        number = 2
        while candidate.lower() in others:
            candidate = f"{name} ({number})"
            number += 1
        return candidate

    def _changed(self):
        self._settings.targets = self._targets
        self.countChanged.emit()
