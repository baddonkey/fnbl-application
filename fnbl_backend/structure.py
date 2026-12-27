"""The folder structure of the targets (record management systems)."""

import logging
import os
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

logger = logging.getLogger(__name__)


DEFAULT_LEVELS = 5
ALL_LEVELS = 0


@dataclass(frozen=True)
class Target:
    name: str
    path: Path
    description: str = ""
    levels: int = DEFAULT_LEVELS  # of subfolders offered to the LLM

    def offers(self, relative: str) -> bool:
        """Whether the subfolder "a/b/c" is within the levels."""
        return self.levels == ALL_LEVELS or relative.count("/") < self.levels


@dataclass(eq=False)
class Folder:
    label: str  # "<target name>/<sub>/<folder>", unique across all targets
    path: Path
    children: list["Folder"] = field(default_factory=list)


def scan_target(
    target: Target,
    cancelled: Callable[[], bool] = lambda: False,
    progress: Callable[[int], None] = lambda count: None,
    unreadable: list[Path] | None = None,
) -> Folder:
    """Read the complete folder tree of a target.

    Hidden folders, symlinks and junctions are skipped. An unreadable root raises
    OSError; unreadable subfolders are logged and added to `unreadable`.
    """
    root = Folder(target.name, target.path)
    pending = [root]
    count = 0
    reported = time.monotonic()

    while pending and not cancelled():
        folder = pending.pop()
        try:
            with os.scandir(folder.path) as entries:
                names = sorted(
                    (
                        entry.name
                        for entry in entries
                        if not entry.name.startswith((".", "$"))
                        and entry.is_dir(follow_symlinks=False)
                        and not entry.is_junction()
                    ),
                    key=str.lower,
                )
        except OSError as error:
            if folder is root:
                raise
            logger.warning("Cannot read %s: %s", folder.path, error)
            if unreadable is not None:
                unreadable.append(folder.path)
            continue

        folder.children = [
            Folder(f"{folder.label}/{name}", folder.path / name) for name in names
        ]
        pending.extend(folder.children)
        count += len(folder.children)
        if time.monotonic() - reported > 0.2:
            reported = time.monotonic()
            progress(count)

    return root


def visible_folders(roots: list[Folder], budget: int) -> list[Folder]:
    """The upper levels of the trees, limited to about `budget` folders.

    Goes breadth first and shows either all children of a folder or none. A single
    root always shows its children, even when they exceed the budget, so that
    descending into a folder always makes progress.
    """
    shown = set(roots)
    queue = deque(roots)

    while queue:
        folder = queue.popleft()
        forced = len(roots) == 1 and folder is roots[0]
        if forced or len(shown) + len(folder.children) <= budget:
            shown.update(folder.children)
            queue.extend(folder.children)

    # depth first order reads like a directory listing
    ordered = []
    stack = list(reversed(roots))
    while stack:
        folder = stack.pop()
        if folder in shown:
            ordered.append(folder)
            stack.extend(reversed(folder.children))
    return ordered


def without_folder(roots: list[Folder], path: Path) -> list[Folder]:
    """The trees without the folder `path`, as a folder cannot be moved into itself."""

    def prune(folder: Folder) -> Folder:
        if not path.is_relative_to(folder.path):
            return folder
        children = [prune(child) for child in folder.children if child.path != path]
        return Folder(folder.label, folder.path, children)

    return [prune(root) for root in roots if not root.path.is_relative_to(path)]


def count_folders(folder: Folder) -> int:
    count = 0
    stack = [folder]
    while stack:
        current = stack.pop()
        count += 1
        stack.extend(current.children)
    return count
