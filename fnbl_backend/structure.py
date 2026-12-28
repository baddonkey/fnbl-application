"""The folder structure of the targets (record management systems)."""

import logging
import os
import re
import time
import unicodedata
from collections import deque
from dataclasses import dataclass, field
from fnmatch import translate
from functools import lru_cache
from pathlib import Path
from typing import Callable

from fnbl_backend.macos import is_bundle

logger = logging.getLogger(__name__)


DEFAULT_LEVELS = 5
ALL_LEVELS = 0

# Technical folders nobody files documents in, the default of the setting
DEFAULT_BLACKLIST = (
    ".*, $*, node_modules, bower_components, __pycache__, cache, caches, log, logs, debug, release, "
    "bin, obj, src, source, temp, tmp, venv, System Volume Information, FOUND.*"
)


@lru_cache(maxsize=16)
def _blacklist_pattern(blacklist: str) -> re.Pattern | None:
    names = [name.strip() for name in re.split(r"[,\n]", blacklist)]
    names = [translate(name) for name in names if name]
    return re.compile("|".join(names), re.IGNORECASE) if names else None


def is_blacklisted(relative: str, blacklist: str) -> bool:
    """Whether the folder "a/b/c" or one of its parents is in the comma separated list."""
    pattern = _blacklist_pattern(blacklist)
    return bool(pattern) and any(map(pattern.match, relative.split("/")))


@dataclass(frozen=True)
class Target:
    name: str
    path: Path
    description: str = ""
    levels: int = DEFAULT_LEVELS  # of subfolders offered to the LLM
    blacklist: str = ""  # names of folders not offered to the LLM, the same for all targets

    def offers(self, relative: str) -> bool:
        """Whether the subfolder "a/b/c" is within the levels and not blacklisted."""
        if self.levels != ALL_LEVELS and relative.count("/") >= self.levels:
            return False
        return not is_blacklisted(relative, self.blacklist)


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

    Hidden folders, symlinks, junctions and bundles of macOS are skipped. An unreadable root raises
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
                        and not is_bundle(entry.path)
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


def _words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text).casefold())


def matching_folders(roots: list[Folder], hint: str) -> list[list[Folder]]:
    """The folders whose name contains words of the hint, best first, each as the path
    from its root. Words of 4 and more letters also match parts: "Hack" finds "Hacks"."""
    wanted = set(_words(hint))
    if not wanted:
        return []

    def matches(name: str) -> tuple[set[str], set[str]]:
        words = _words(name)
        exact = wanted.intersection(words)
        partial = {
            want
            for want in wanted - exact
            for word in words
            if (len(want) >= 4 and want in word) or (len(word) >= 4 and want.startswith(word))
        }
        return exact, partial

    found = []
    stack = [([root], frozenset()) for root in reversed(roots)]
    while stack:
        path, above = stack.pop()
        exact, partial = matches(path[-1].label.rsplit("/", 1)[-1])
        if exact or partial:
            # "Security/Hacks" prefers the Hacks below Security to other ones
            context = len(above - exact - partial)
            found.append(((-len(exact), -len(partial), -context, len(path)), path))
        above = above | exact | partial
        stack.extend(([*path, child], above) for child in reversed(path[-1].children))
    found.sort(key=lambda match: match[0])
    return [path for _, path in found]


def visible_folders(roots: list[Folder], budget: int, hint: str = "") -> list[Folder]:
    """The upper levels of the trees, limited to about `budget` folders.

    Folders matching the hint come first, together with their parents. They get at most
    a quarter of the budget, as a common word may match hundreds of folders.

    The rest goes breadth first and shows either all children of a folder or none. A
    single root always shows its children, even when they exceed the budget, so that
    descending into a folder always makes progress.
    """
    shown = set(roots)
    for path in matching_folders(roots, hint):
        if len(shown.union(path)) <= len(roots) + budget // 4:
            shown.update(path)

    queue = deque(roots)

    while queue:
        folder = queue.popleft()
        forced = len(roots) == 1 and folder is roots[0]
        if forced or len(shown.union(folder.children)) <= budget:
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
