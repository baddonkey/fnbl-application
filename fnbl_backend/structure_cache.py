"""Remembers the folder structure of the targets, also between two runs."""

import hashlib
import json
import logging
import threading
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Callable

from fnbl_backend.macos import is_bundle
from fnbl_backend.structure import ALL_LEVELS, Folder, Target, scan_target

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Structure:
    path: str
    scanned: str  # ISO date and time
    folders: list[str]  # relative to the target, "a/b", parents before their children
    unreadable: int = 0

    def to_tree(self, target: Target) -> Folder:
        """The folders the target offers: within its levels and not blacklisted."""
        root = Folder(target.name, target.path)
        by_path = {"": root}
        for relative in filter(target.offers, self.folders):
            parent_path, _, name = relative.rpartition("/")
            parent = by_path[parent_path]
            folder = Folder(f"{parent.label}/{name}", parent.path / name)
            parent.children.append(folder)
            by_path[relative] = folder
        for folder in by_path.values():
            folder.children.sort(key=lambda child: child.path.name.lower())
        return root


class StructureCache:
    """Used by the GUI thread and by the workers."""

    def __init__(self, directory: Path):
        self._directory = directory
        self._structures: dict[Path, Structure | None] = {}
        self._lock = threading.RLock()

    def get(self, path: Path) -> Structure | None:
        with self._lock:
            if path not in self._structures:
                self._structures[path] = self._load(path)
            return self._structures[path]

    def refresh(
        self,
        target: Target,
        cancelled: Callable[[], bool] = lambda: False,
        progress: Callable[[int], None] = lambda count: None,
    ) -> Structure | None:
        """Read the structure from the disk. None if cancelled; the old one is kept then,
        and also if the target is not available (OSError)."""
        unreadable: list[Path] = []
        root = scan_target(target, cancelled, progress, unreadable)
        if cancelled():
            return None

        folders = []
        pending = list(root.children)
        while pending:
            folder = pending.pop()
            folders.append(folder.label[len(target.name) + 1 :])
            pending.extend(folder.children)

        now = datetime.now().isoformat(timespec="seconds")
        structure = Structure(str(target.path), now, folders, len(unreadable))
        self._store(target.path, structure)
        logger.info("Read %d folders of %s", len(folders), target.path)
        return structure

    def tree(self, target: Target, cancelled=lambda: False, progress=lambda count: None) -> Folder:
        """The remembered structure; read from the disk only if there is none yet."""
        structure = self.get(target.path) or self.refresh(target, cancelled, progress)
        return structure.to_tree(target) if structure else Folder(target.name, target.path)

    def forget(self, path: Path):
        with self._lock:
            self._structures.pop(path, None)
            self._file(path).unlink(missing_ok=True)

    def add_folder(self, folder: Path):
        """Take over a folder created by the application."""
        for path, structure, relative in self._containing(folder):
            parent = relative.rpartition("/")[0]
            known = structure.folders
            if relative not in known and (not parent or parent in known):
                self._store(path, replace(structure, folders=[*known, relative]))

    def add_tree(self, folder: Path):
        """Take over a folder with all its subfolders, after moving it into a target."""
        if self._containing(folder) and not is_bundle(folder):
            pending = [scan_target(Target(folder.name, folder))]
            while pending:
                current = pending.pop()
                self.add_folder(current.path)
                pending.extend(current.children)

    def remove_folder(self, folder: Path):
        for path, structure, relative in self._containing(folder):
            folders = [
                known
                for known in structure.folders
                if known != relative and not known.startswith(relative + "/")
            ]
            self._store(path, replace(structure, folders=folders))

    def _containing(self, folder: Path):
        with self._lock:
            return [
                (path, structure, folder.relative_to(path).as_posix())
                for path, structure in self._structures.items()
                if structure and folder != path and folder.is_relative_to(path)
            ]

    def _file(self, path: Path) -> Path:
        return self._directory / f"{hashlib.sha256(str(path).encode()).hexdigest()[:24]}.json"

    def _load(self, path: Path) -> Structure | None:
        try:
            structure = Structure(**json.loads(self._file(path).read_text(encoding="utf-8")))
            structure.to_tree(Target("check", path, levels=ALL_LEVELS))
            datetime.fromisoformat(structure.scanned)
            return structure
        except FileNotFoundError:
            return None
        except Exception as error:
            logger.warning("Ignoring the damaged structure of %s: %s", path, error)
            return None

    def _store(self, path: Path, structure: Structure):
        with self._lock:
            self._structures[path] = structure
            try:
                self._directory.mkdir(parents=True, exist_ok=True)
                file = self._file(path)
                temporary = file.with_suffix(".tmp")
                temporary.write_text(
                    json.dumps(asdict(structure), ensure_ascii=False), encoding="utf-8"
                )
                temporary.replace(file)
            except OSError as error:
                logger.error("Cannot save the structure of %s: %s", path, error)
