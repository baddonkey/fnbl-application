import logging
import os
from pathlib import Path

from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtGui import QStandardItem, QStandardItemModel

from fnbl_backend.macos import is_bundle

logger = logging.getLogger(__name__)


class TreeModel(QStandardItemModel):
    """The source folder tree. Subfolders are loaded when a node gets expanded."""

    AbsolutePathRole = Qt.ItemDataRole.UserRole + 1
    PlaceholderRole = Qt.ItemDataRole.UserRole + 2

    def add_node(self, parent, name: str, absolute_path: str) -> QStandardItem:
        item = self._create(name, absolute_path)
        parent.appendRow(item)
        return item

    def add_leaf(self, name: str) -> QStandardItem:
        """A node which is not a folder."""
        item = QStandardItem(name)
        self.appendRow(item)
        return item

    def _create(self, name: str, absolute_path: str) -> QStandardItem:
        item = QStandardItem(name)
        item.setData(absolute_path, self.AbsolutePathRole)

        placeholder = QStandardItem()
        placeholder.setData(True, self.PlaceholderRole)
        item.appendRow(placeholder)
        return item

    def load_children(self, index: QModelIndex):
        item = self.itemFromIndex(index) if index.isValid() else None
        if item is None or item.rowCount() != 1:
            return
        if not item.child(0).data(self.PlaceholderRole):
            return

        # Remove the placeholder last: a node without children would collapse again.
        for name, path in self._read(item.data(self.AbsolutePathRole)) or []:
            self.add_node(item, name, path)
        item.removeRow(0)

    def find(self, path: Path) -> QStandardItem | None:
        """The node of a folder, if it is loaded."""
        parent = self.invisibleRootItem()
        while True:
            for row in range(parent.rowCount()):
                child = parent.child(row)
                child_path = child.data(self.AbsolutePathRole)
                if child_path and path.is_relative_to(child_path):
                    if path == Path(child_path):
                        return child
                    parent = child
                    break
            else:
                return None

    def refresh(self):
        """Take over added and removed subfolders of all nodes which were read so far."""
        nodes = [self.invisibleRootItem().child(row) for row in range(self.rowCount())]
        while nodes:
            node = nodes.pop()
            path = node.data(self.AbsolutePathRole)
            if path:  # not a placeholder
                self.sync(Path(path))
                nodes += [node.child(row) for row in range(node.rowCount())]

    def sync(self, path: Path):
        """Take over added and removed subfolders, leaving the other nodes as they are."""
        item = self.find(path)
        if item is None or (item.rowCount() == 1 and item.child(0).data(self.PlaceholderRole)):
            return  # gets read when it is expanded
        directories = self._read(str(path))
        if directories is None:
            return

        wanted = {folder for _, folder in directories}
        for row in reversed(range(item.rowCount())):
            if item.child(row).data(self.AbsolutePathRole) not in wanted:
                item.removeRow(row)
        for row, (name, folder) in enumerate(directories):
            child = item.child(row)
            if child is None or child.data(self.AbsolutePathRole) != folder:
                # the variant with a list: PySide loses the item with the other one
                item.insertRow(row, [self._create(name, folder)])

    @staticmethod
    def _read(path: str) -> list[tuple[str, str]] | None:
        try:
            with os.scandir(path) as entries:
                return sorted(
                    (
                        (entry.name, entry.path)
                        for entry in entries
                        if not entry.name.startswith((".", "$"))
                        and entry.is_dir(follow_symlinks=False)
                        and not is_bundle(entry.path)
                    ),
                    key=lambda directory: directory[0].lower(),
                )
        except OSError as error:
            logger.warning("Cannot read %s: %s", path, error)
            return None
