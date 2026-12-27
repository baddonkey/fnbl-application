import logging

from PySide6.QtCore import QThread, Signal

from fnbl_backend.structure import Target
from fnbl_backend.structure_cache import StructureCache

logger = logging.getLogger(__name__)


class ScanWorker(QThread):
    """Reads the folder structure of targets into the cache."""

    statusChanged = Signal(str)
    progressChanged = Signal(int)
    scanned = Signal(object)  # Target
    failed = Signal(object, str)  # Target, message

    def __init__(self, cache: StructureCache, targets: list[Target], parent=None):
        super().__init__(parent)
        self.cancelled = False
        self._cache = cache
        self._targets = targets

    def run(self):
        for number, target in enumerate(self._targets):
            self.statusChanged.emit(f"Reading {target.name} ...")
            try:
                structure = self._cache.refresh(
                    target,
                    self.isInterruptionRequested,
                    lambda count: self.statusChanged.emit(
                        f"Reading {target.name}: {count} folders"
                    ),
                )
            except Exception as error:
                logger.error("Cannot read %s: %s", target.path, error)
                self.failed.emit(target, f"Refresh failed: {target.path} is not available")
            else:
                if structure is None:
                    self.cancelled = True
                    return
                self.scanned.emit(target)
            self.progressChanged.emit(int((number + 1) / len(self._targets) * 100))
