import logging
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QFile, Property, QModelIndex, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from fnbl_backend.file_manager import file_manager
from fnbl_backend.file_table import FileItem, FileTableModel
from fnbl_backend.locator import Suggestion
from fnbl_backend.macos import is_bundle
from fnbl_backend.move_worker import MoveWorker, RenameWorker
from fnbl_backend.namer import clean_filename
from fnbl_backend.prompts import BOTH, LOCATIONS, NAMES
from fnbl_backend.scan_worker import ScanWorker
from fnbl_backend.settings import Settings
from fnbl_backend.structure import Target
from fnbl_backend.suggest import BothWorker, LocationWorker, NameWorker, SuggestWorker
from fnbl_backend.target_model import TargetModel
from fnbl_backend.treemodel import TreeModel

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Batch:
    """What was renamed or moved with one click."""

    mode: str
    pairs: list[tuple[Path, Path]]  # original, current


class Backend(QObject):
    treeReloaded = Signal()
    folderOpened = Signal(QModelIndex)
    filesOpened = Signal()
    messageChanged = Signal()
    runningChanged = Signal()
    progressChanged = Signal()
    statusChanged = Signal()
    statisticsChanged = Signal()
    canUndoChanged = Signal()
    targetsMissing = Signal()

    def __init__(
        self,
        tree: TreeModel,
        table: FileTableModel,
        targets: TargetModel,
        settings: Settings,
        parent=None,
    ):
        super().__init__(parent)
        self._tree = tree
        self._table = table
        self._targets = targets
        self._settings = settings
        self._folder: Path | None = None
        self._files: list[Path] | None = None  # shown instead of a folder
        self._worker: SuggestWorker | MoveWorker | ScanWorker | None = None
        self._history: list[Batch] = []  # of both modes, to be undone in reverse order
        self._done: list[tuple[Path, Path]] = []  # results of the running move or undo
        self._problems: list[tuple[Path, str]] = []
        self._message = ""
        self._progress = 0
        self._status = ""
        self._statistics = ""
        targets.added.connect(lambda target: self._refresh([target]))

    # -- the folder structure of the targets

    @Slot(int)
    def refreshTarget(self, row: int):
        self._refresh(self._targets.targets[row : row + 1])

    @Slot()
    def refreshAllTargets(self):
        self._refresh(self._targets.targets)

    def _refresh(self, targets: list[Target]):
        if self._worker is not None or not targets:
            return
        worker = ScanWorker(self._targets.cache, targets, self)
        worker.scanned.connect(self._scanned)
        worker.failed.connect(self._scan_failed)
        self._start(worker, self._scan_finished)

    @Slot(object)
    def _scanned(self, target: Target):
        self._targets.structure_changed(target)

    @Slot(object, str)
    def _scan_failed(self, target: Target, message: str):
        self._targets.structure_changed(target, message)

    @Slot()
    def _scan_finished(self):
        self._set_message("Cancelled" if self._worker.cancelled else "Target folders refreshed")
        self._release_worker()

    # -- state shown in the UI

    @Property(str, notify=messageChanged)
    def message(self) -> str:
        return self._message

    @Property(bool, notify=runningChanged)
    def running(self) -> bool:
        return self._worker is not None

    @Property(int, notify=progressChanged)
    def progress(self) -> int:
        return self._progress

    @Property(str, notify=statusChanged)
    def status(self) -> str:
        return self._status

    @Property(str, notify=statisticsChanged)
    def statistics(self) -> str:
        """What Ollama reported, empty if the current or last action did not use it."""
        return self._statistics

    @Slot(str)
    def _set_statistics(self, statistics: str):
        self._statistics = statistics
        self.statisticsChanged.emit()

    @Property(bool, notify=canUndoChanged)
    def canUndo(self) -> bool:
        return bool(self._history)

    @Property(str, notify=canUndoChanged)
    def undoText(self) -> str:
        mode = self._history[-1].mode if self._history else LOCATIONS
        return {NAMES: "Undo Rename", LOCATIONS: "Undo Move", BOTH: "Undo Rename and Move"}[mode]

    def _set_message(self, message: str):
        self._message = message
        self.messageChanged.emit()

    @Slot(str)
    def _set_status(self, status: str):
        self._status = status
        self.statusChanged.emit()

    @Slot(int)
    def _set_progress(self, progress: int):
        self._progress = progress
        self.progressChanged.emit()

    # -- browsing the source folder

    @Slot(QUrl)
    def openFolder(self, folder_url: QUrl):
        self.open_folder(Path(folder_url.toLocalFile()))
        self._settings.source_folder = folder_url.toLocalFile()

    def open_files(self, files: list[Path]):
        """Only these files, chosen in the file manager, until a folder is opened."""
        self._files = list(files)
        self._folder = None
        self._tree.clear()
        self._tree.add_leaf(f"Chosen files ({len(files)})")
        self._reload_files()
        self.treeReloaded.emit()
        self.filesOpened.emit()

    def suggest_all(self):
        self.suggest(range(self._table.rowCount()))

    def open_folder(self, folder: Path):
        self._files = None
        self._tree.clear()
        root = self._tree.add_node(self._tree, folder.name or str(folder), str(folder))
        self._tree.load_children(root.index())
        self.treeReloaded.emit()

    @Slot(QModelIndex)
    def treeNodeSelected(self, index: QModelIndex):
        path = index.data(TreeModel.AbsolutePathRole)
        if path:
            self._folder = Path(path)
            self._set_message(path)
            self._reload_files()
        elif self._files is not None:
            self._reload_files()

    @Slot(QModelIndex)
    def treeNodeExpanded(self, index: QModelIndex):
        self._tree.load_children(index)

    @Slot()
    def refresh(self):
        """Read the tree and the files again. The folder, the selection, the hints and the
        suggestions stay as they are."""
        self._tree.refresh()  # selects another folder if the current one is gone
        self._reload_files()

    def _reload_files(self):
        if self._files is not None:
            self._table.show_files(self._files)
            return
        if self._folder is None:
            return
        try:
            self._table.reload(self._folder)
        except OSError as error:
            logger.warning("Cannot read %s: %s", self._folder, error)
            self._table.clear()
            self._set_message(f"Cannot read {self._folder}")

    @Slot(int)
    def openFile(self, row: int):
        item = self._table.item_at(row)
        if item and item.is_folder and not is_bundle(item.path):
            self._tree.load_children(self._tree.find(item.path.parent).index())
            node = self._tree.find(item.path)
            if node:
                self.folderOpened.emit(node.index())
        elif item:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(item.path)))

    @Slot(int)
    def openLocation(self, row: int):
        """Show the file or folder in the file manager."""
        item = self._table.item_at(row)
        if not item:
            return
        if not item.path.exists():
            self._set_message(f"{item.path} does not exist anymore")
            return
        try:
            if sys.platform == "win32":
                # as a string: Explorer needs the quotes only around the path
                subprocess.Popen(f'explorer /select,"{item.path}"')
            elif sys.platform == "darwin":
                subprocess.Popen(["open", "-R", str(item.path)])
            else:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(item.path.parent)))
        except OSError as error:
            logger.warning("Cannot show %s: %s", item.path, error)
            self._set_message(f"Cannot show {item.path}")

    @Slot("QStringList")
    def deleteFiles(self, paths: list[str]):
        """Move files to the recycle bin, never folders. Without a recycle bin, as on some
        network drives, they stay where they are.

        By path, as the rows may have changed while the user was asked."""
        if self._worker is not None:
            return
        deleted, failed = [], []
        for path in paths:
            row = self._table.row_of(Path(path))
            item = self._table.item_at(row)
            if not item or item.is_folder:
                continue
            if _move_to_trash(item.path):
                logger.info("Moved to the recycle bin: %s", item.path)
                deleted.append(item.path)
                self._table.remove(row)
            else:
                logger.warning("Cannot move to the recycle bin: %s", item.path)
                failed.append(item.path)
        self._set_statistics("")
        if failed:
            self._set_message(
                f"{len(deleted)} moved to the recycle bin, {len(failed)} failed: {failed[-1]}"
            )
        elif len(deleted) == 1:
            self._set_message(f"Moved to the recycle bin: {deleted[0]}")
        elif deleted:
            self._set_message(f"{len(deleted)} files moved to the recycle bin")

    # -- names or locations

    @Slot(str)
    def setMode(self, mode: str):
        self._table.set_mode(mode)
        if self._files is None:  # not the mode for the next start otherwise
            self._settings.setMode(mode)

    @Slot("QVariantList")
    def suggest(self, rows):
        if self._worker is not None:
            return
        items = [self._table.item_at(int(row)) for row in rows]
        items = [item for item in items if item]
        if self._table.mode == NAMES:
            self._suggest_names(items)
        else:
            self._suggest_locations(items)

    @Slot(int)
    def discard(self, row: int):
        """Discard the suggestion of the current mode only."""
        if self._table.mode != LOCATIONS:
            self._table.set_name(row)
        if self._table.mode != NAMES:
            self._table.set_suggestion(row)

    # -- suggesting and accepting a name

    def _suggest_names(self, items: list[FileItem]):
        files = [(item.path, item.name_hint) for item in items if not item.is_folder]
        if not files:
            self._set_message("Select one or more files first. Folders are not renamed.")
            return
        worker = NameWorker(files, *self._llm(NAMES), parent=self)
        worker.suggested.connect(self._name_suggested)
        worker.failed.connect(self._name_failed)
        self._start(worker, self._suggest_finished)

    def _llm(self, mode: str) -> tuple[str, str, str, int]:
        settings = self._settings
        return (
            settings.ollamaUrl,
            settings.modelName,
            settings.prompt_text(mode),
            settings.tokenLimit,
        )

    @Slot(object, object)
    def _name_suggested(self, file: Path, name: str):
        note = "The name is fine already" if name == file.name else ""
        self._table.set_name(self._table.row_of(file), name, note)

    @Slot(object, str)
    def _name_failed(self, file: Path, message: str):
        self._table.set_name(self._table.row_of(file), "", message, failed=True)

    @Slot("QVariantList")
    def rename(self, rows):
        if self._worker is not None:
            return
        jobs = []
        for row in sorted({int(row) for row in rows}):
            item = self._table.item_at(row)
            if not item or not item.renamable:
                continue
            try:
                name = clean_filename(item.new_name, item.path)
            except ValueError as error:
                self._table.set_name(row, item.new_name, str(error), failed=True)
                continue
            if name == item.path.name:
                self._table.set_name(row)
            else:
                jobs.append((item.path, name))
        if not jobs:
            self._set_message("Nothing to rename. Let the system suggest a name or type one.")
            return
        worker = RenameWorker(jobs, self._targets.cache, parent=self)
        self._start_moving(worker, self._rename_finished)

    def _renamed(self, old: Path, new: Path, note: str = ""):
        self._table.renamed(old, new, note)
        if self._files is not None:
            self._files = [new if file == old else file for file in self._files]

    @Slot()
    def _rename_finished(self):
        for old, new in self._done:
            self._renamed(old, new, f"Renamed, before: {old.name}")
        for old, message in self._problems:
            row = self._table.row_of(old)
            item = self._table.item_at(row)
            if item:
                self._table.set_name(row, item.new_name, f"Not renamed: {message}", failed=True)
        self._remember(NAMES)
        self._report("renamed")
        self._release_worker()

    # -- suggesting a location

    def _suggest_locations(self, items: list[FileItem]):
        if not self._targets.targets:
            self.targetsMissing.emit()
            return
        both = self._table.mode == BOTH
        files = [(item.path, item.both_hint if both else item.hint) for item in items]
        if not files:
            self._set_message("Select one or more files or folders first")
            return

        options = {
            "targets": self._targets.targets,
            "cache": self._targets.cache,
            "folder_limit": self._settings.folderLimit,
            "parent": self,
        }
        if both:
            prompt = self._settings.prompt_text(NAMES)
            worker = BothWorker(files, *self._llm(LOCATIONS), name_prompt=prompt, **options)
            worker.named.connect(self._name_suggested)
            worker.naming_failed.connect(self._name_failed)
        else:
            worker = LocationWorker(files, *self._llm(LOCATIONS), **options)
        worker.suggested.connect(self._suggested)
        worker.failed.connect(self._failed)
        self._start(worker, self._suggest_finished)

    @Slot()
    def cancel(self):
        if self._worker is not None:
            self._set_status("Cancelling after the current step ...")
            self._worker.requestInterruption()

    @Slot(object, object)
    def _suggested(self, file: Path, suggestion: Suggestion):
        row = self._table.row_of(file)
        folder = suggestion.folder
        if folder is None:
            self._table.set_suggestion(row, None, "No suitable folder", suggestion.reason)
        elif _same_folder(folder.path, file.parent):
            self._table.set_suggestion(
                row, None, folder.label, f"Already in the right place. {suggestion.reason}"
            )
        else:
            self._table.set_suggestion(row, folder.path, folder.label, suggestion.reason)

    @Slot(object, str)
    def _failed(self, file: Path, message: str):
        self._table.set_suggestion(
            self._table.row_of(file), None, "No suggestion", message, failed=True
        )

    @Slot()
    def _suggest_finished(self):
        worker = self._worker
        for target in self._targets.targets:
            self._targets.structure_changed(target)  # may have been read just now
        if worker.error:
            self._set_message(worker.error)
        elif worker.cancelled:
            self._set_message("Cancelled")
        else:
            self._set_message("Done. Check the suggestions before you accept them.")
        self._release_worker()

    @Slot(int, QUrl)
    def chooseLocation(self, row: int, folder_url: QUrl):
        """Override the suggestion by any folder. Only the LLM is limited to the targets."""
        item = self._table.item_at(row)
        if not item:
            return
        folder = Path(folder_url.toLocalFile())
        problem = ""
        if not folder.is_absolute() or not folder.is_dir():
            problem = f"{folder} is not available"
        elif item.is_folder and folder.is_relative_to(item.path):
            problem = "A folder cannot be moved into itself"
        if problem:
            # Never keep the suggestion: it would be accepted instead of the choice of the user.
            logger.info("Cannot use the chosen folder %s: %s", folder, problem)
            self._table.set_suggestion(row, note=f"Not possible: {problem}", failed=True)
            self._set_message(problem)
            return

        logger.info("Chosen manually for %s: %s", item.path, folder)
        self._table.set_suggestion(row, folder, self._location_label(folder), "Chosen manually")

    def _location_label(self, folder: Path) -> str:
        """Like the ones of the LLM within a target, otherwise the whole path."""
        matches = [t for t in self._targets.targets if folder.is_relative_to(t.path)]
        if not matches:
            return folder.as_posix().strip("/") or folder.as_posix()
        # the innermost target wins if targets are nested
        target = max(matches, key=lambda t: len(t.path.parts))
        return "/".join((target.name, *folder.relative_to(target.path).parts))

    @Slot(int, result=QUrl)
    def locationUrl(self, row: int) -> QUrl:
        """Where the dialog to choose a location starts."""
        item = self._table.item_at(row)
        if item and item.destination:
            return QUrl.fromLocalFile(str(item.destination))
        targets = self._targets.targets
        if targets:
            return QUrl.fromLocalFile(str(targets[0].path))
        return QUrl.fromLocalFile(str(item.path.parent)) if item else QUrl()

    # -- moving

    @Slot("QVariantList")
    def move(self, rows):
        if self._worker is not None:
            return
        items = [self._table.item_at(row) for row in sorted({int(row) for row in rows})]
        items = [item for item in items if item and item.movable]
        if not items:
            self._set_message("Nothing to move. Let the system suggest a location first.")
            return
        jobs = [(item.path, item.destination, "") for item in items]
        self._start_moves(jobs, self._move_finished)

    @Slot("QVariantList")
    def accept(self, rows):
        """Rename and move in one step. If only one of them is suggested, do only this."""
        if self._worker is not None:
            return
        jobs, invalid = [], False
        for row in sorted({int(row) for row in rows}):
            item = self._table.item_at(row)
            if not item:
                continue
            name = ""
            if item.renamable:
                try:
                    name = clean_filename(item.new_name, item.path)
                except ValueError as error:
                    self._table.set_name(row, item.new_name, str(error), failed=True)
                    invalid = True
                    continue
                if name == item.path.name:
                    name = ""
            if item.movable:
                jobs.append((item.path, item.destination, name))
            elif name:
                jobs.append((item.path, None, name))
        if not jobs:
            self._set_message(
                "Nothing accepted. Correct the name first."
                if invalid
                else "Nothing to accept. Let the system suggest something first."
            )
            return
        self._start_moves(jobs, self._accept_finished)

    def _start_moves(self, jobs: list[tuple], finished):
        targets = self._targets.targets
        if any(t.path.is_relative_to(job[0]) for job in jobs for t in targets):
            self._set_message("A folder which contains a target cannot be moved")
            return
        self._start_moving(MoveWorker(jobs, self._targets.cache, parent=self), finished)

    @Slot()
    def undo(self):
        if self._worker is not None or not self._history:
            return
        batch = self._history[-1]
        kind = RenameWorker if batch.mode == NAMES else MoveWorker
        # in reverse, as a file may have taken over the old name of another one
        worker = kind(batch.pairs[::-1], self._targets.cache, undo=True, parent=self)
        self._start_moving(worker, self._undo_finished)

    def _remember(self, mode: str):
        if self._done:
            self._history.append(Batch(mode, self._done))
            self.canUndoChanged.emit()

    def _report(self, verb: str):
        count = len(self._done)
        if self._problems:
            self._set_message(f"{count} {verb}, {len(self._problems)} failed")
        elif self._worker.cancelled:
            self._set_message(f"Cancelled, {count} {verb}")
        elif count == 1:
            self._set_message(f"1 {verb}: {self._done[0][1]}")
        else:
            self._set_message(f"{count} {verb}")

    def _start_moving(self, worker: MoveWorker, finished):
        self._done = []
        self._problems = []
        worker.moved.connect(self._moved)
        worker.failed.connect(self._move_failed)
        self._start(worker, finished)

    @Slot(object, object)
    def _moved(self, source: Path, destination: Path):
        self._done.append((source, destination))

    @Slot(object, str)
    def _move_failed(self, source: Path, message: str):
        self._problems.append((source, message))

    @Slot()
    def _move_finished(self):
        self._finish_moves(LOCATIONS, "moved and verified")

    @Slot()
    def _accept_finished(self):
        self._finish_moves(BOTH, "accepted")

    def _finish_moves(self, mode: str, verb: str):
        for source, new in self._done:
            row = self._table.row_of(source)
            if new.parent == source.parent:
                self._renamed(source, new, f"Renamed, before: {source.name}")
            elif row >= 0:
                self._table.remove(row)
        for source, message in self._problems:
            row = self._table.row_of(source)
            item = self._table.item_at(row)
            if item and item.destination:
                self._table.set_suggestion(
                    row, item.destination, item.location, f"Not moved: {message}", failed=True
                )
            elif item:
                self._table.set_name(row, item.new_name, f"Not renamed: {message}", failed=True)
        self._structure_moved()
        self._remember(mode)
        self._report(verb)
        self._release_worker()

    @Slot()
    def _undo_finished(self):
        batch = self._history.pop()
        undone = {original for original, _ in self._done}
        for original, current in reversed(batch.pairs):
            if original in undone and original.parent == current.parent:  # only renamed
                self._renamed(current, original)
        remaining = [pair for pair in batch.pairs if pair[0] not in undone]
        # If nothing worked, drop the batch, or it would block the older ones.
        if remaining and (undone or self._worker.cancelled):
            self._history.append(Batch(batch.mode, remaining))

        if self._problems:
            self._set_message(f"{len(undone)} undone, failed: {self._problems[0][1]}")
        else:
            verb = {NAMES: "renamed back", LOCATIONS: "moved back", BOTH: "restored"}[batch.mode]
            self._set_message(f"{len(undone)} item(s) {verb}")
        self.canUndoChanged.emit()
        self._structure_moved()
        self._reload_files()
        self._release_worker()

    def _structure_moved(self):
        """Show moved and created folders in the tree and in the list of targets."""
        parents = {path.parent for pair in self._done for path in pair}
        for folder in parents | {parent.parent for parent in parents}:
            self._tree.sync(folder)
        for target in self._targets.targets:
            self._targets.structure_changed(target)

    # -- the command in the menu of the file manager

    @Slot(result=str)
    def fileManager(self) -> str:
        """Its name, empty if there is no supported one."""
        manager = file_manager()
        return manager.name if manager else ""

    @Slot(result=bool)
    def fileManagerCommand(self) -> bool:
        manager = file_manager()
        return manager is not None and manager.registered()

    @Slot(bool)
    def setFileManagerCommand(self, wanted: bool):
        manager = file_manager()
        if manager is None or manager.registered() == wanted:
            return
        try:
            manager.register() if wanted else manager.unregister()
        except OSError as error:
            logger.exception("Changing the command of %s failed", manager.name)
            self._set_message(f"Cannot change the menu of {manager.name}: {error}")
        else:
            self._set_message(f"{'Added to' if wanted else 'Removed from'} the menu of {manager.name}")

    # -- the worker, only one at a time

    def _start(self, worker, finished):
        self._worker = worker
        worker.statusChanged.connect(self._set_status)
        worker.progressChanged.connect(self._set_progress)
        worker.finished.connect(finished)
        self._set_statistics("")  # those of the last suggestions do not belong to this
        if isinstance(worker, SuggestWorker):
            worker.statisticsChanged.connect(self._set_statistics)
        self._set_progress(0)
        self._set_status("Starting ...")
        self.runningChanged.emit()
        worker.start()

    def _release_worker(self):
        worker, self._worker = self._worker, None
        worker.deleteLater()
        self.runningChanged.emit()

    def stop(self, milliseconds: int = 3000) -> bool:
        """Stop the worker. False if it is still waiting for the LLM."""
        if self._worker is None:
            return True
        self._worker.requestInterruption()
        if isinstance(self._worker, MoveWorker):
            return self._worker.wait()  # completes the current file
        return self._worker.wait(milliseconds)


def _move_to_trash(path: Path) -> bool:
    result = QFile.moveToTrash(str(path))
    return result[0] if isinstance(result, tuple) else result


def _same_folder(a: Path, b: Path) -> bool:
    try:
        return a.samefile(b)
    except OSError:
        return a == b
