import logging
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from fnbl_backend.folder_mover import move_folder, undo_move_folder
from fnbl_backend.mover import move_file, rename_file, undo_move, undo_rename
from fnbl_backend.structure_cache import StructureCache

logger = logging.getLogger(__name__)


class MoveCancelled(Exception):
    pass


class MoveWorker(QThread):
    """Moves files and folders, or undoes it, outside of the GUI thread.

    The jobs are (source, folder, subfolder, new name), or (original, current) with `undo`.
    Without a folder a file is only renamed, without a new name only moved."""

    verb = "Moving and verifying"

    statusChanged = Signal(str)
    progressChanged = Signal(int)
    moved = Signal(object, object)  # first path of the job, new path
    failed = Signal(object, str)  # first path of the job, message

    def __init__(self, jobs: list[tuple], cache: StructureCache, undo=False, parent=None):
        super().__init__(parent)
        self.cancelled = False
        self._jobs = jobs
        self._cache = cache
        self._undo = undo

    def run(self):
        for number, job in enumerate(self._jobs):
            if self.isInterruptionRequested():
                self.cancelled = True
                return
            self.statusChanged.emit(f"{self.verb} {job[0].name}")
            try:
                result = self._run_undo(*job) if self._undo else self._run_move(*job)
            except MoveCancelled:
                self.cancelled = True
                return
            except Exception as error:
                logger.error("%s %s failed: %s", self.verb, job[0], error)
                self.failed.emit(job[0], str(error))
            else:
                self.moved.emit(job[0], result)
            self.progressChanged.emit(int((number + 1) / len(self._jobs) * 100))

    def _run_move(self, source: Path, folder: Path | None, subfolder: str, name: str = "") -> Path:
        if folder is None:
            return rename_file(source, name)
        if not source.is_dir():
            return move_file(source, folder, subfolder, name)
        moved = move_folder(source, folder, self._ticker(source.name))
        self._update_cache(source, moved)
        return moved

    def _run_undo(self, original: Path, current: Path) -> Path:
        if not current.is_dir():
            if original.parent == current.parent:
                return undo_rename(original, current)
            return undo_move(original, current)
        undo_move_folder(original, current, self._ticker(original.name))
        self._update_cache(current, original)
        return original

    def _ticker(self, name: str):
        def tick(done: int, total: int):
            if self.isInterruptionRequested():
                raise MoveCancelled
            if done % 10 == 0:
                self.statusChanged.emit(f"Moving and verifying {name}: {done} of {total} files")

        return tick

    def _update_cache(self, old: Path, new: Path):
        try:
            self._cache.remove_folder(old)
            self._cache.add_tree(new)
        except OSError as error:  # the move itself was successful
            logger.warning("Cannot update the structure for %s: %s", new, error)


class RenameWorker(MoveWorker):
    """The jobs are (file, new name), or (original, current) with `undo`."""

    verb = "Renaming"

    def _run_move(self, file: Path, name: str) -> Path:
        return rename_file(file, name)

    def _run_undo(self, original: Path, current: Path) -> Path:
        return undo_rename(original, current)
