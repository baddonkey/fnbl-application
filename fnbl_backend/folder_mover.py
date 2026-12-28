"""Moves whole folders safely: copy everything, verify every file by SHA-256, and only
then remove the source. Existing folders are never merged or overwritten."""

import logging
import os
import shutil
import stat
import uuid
from pathlib import Path
from typing import Callable

from fnbl_backend.macos import copy_attributes, copy_stat, refuse_locked
from fnbl_backend.mover import VerificationError, copy_verified, keep_times, patiently

logger = logging.getLogger(__name__)

Tick = Callable[[int, int], None]  # files done, files in total; may raise to cancel


def move_folder(source: Path, folder: Path, tick: Tick = lambda done, total: None) -> Path:
    """Move `source` with its content into the existing `folder`."""
    if not folder.is_dir():
        raise NotADirectoryError(f"Folder not found: {folder}")
    return _safe_move(source, folder / source.name, True, tick)


def undo_move_folder(original: Path, current: Path, tick: Tick = lambda done, total: None) -> Path:
    if original.exists():
        raise FileExistsError(f"There is already something at {original}")
    if not original.parent.is_dir():
        raise NotADirectoryError(f"Folder not found: {original.parent}")
    return _safe_move(current, original, False, tick)


def _safe_move(source: Path, wanted: Path, rename: bool, tick: Tick) -> Path:
    if not source.is_dir():
        raise FileNotFoundError(f"Folder not found: {source}")
    if wanted.resolve().is_relative_to(source.resolve()):
        raise ValueError("A folder cannot be moved into itself")

    before = _snapshot(source)
    part = wanted.parent / f".fnbl-{uuid.uuid4().hex[:8]}"
    claimed = source.parent / f".fnbl-{uuid.uuid4().hex[:8]}"
    copy = part
    try:
        _copy(source, part, before, tick)
        copy = _rename_free(part, wanted, rename)

        # Take the source away from everybody else. This fails if a file in it is in use.
        try:
            patiently(lambda: source.rename(claimed))
        except OSError as error:
            raise OSError(f"The folder is in use: {error}") from error
        try:
            if _snapshot(claimed) != before:
                raise VerificationError("The folder was changed meanwhile. It was not moved.")
        except BaseException:
            try:
                patiently(lambda: claimed.rename(source), seconds=15)
            except OSError as error:
                raise OSError(f"Not moved, but the source folder is now named {claimed}") from error
            raise
    except BaseException:
        # The source is complete, so take back the copy.
        if copy.exists():
            _remove_tree(copy)
        raise

    # From here on the verified copy is the valid one, whatever happens.
    files = sum(1 for entry in before.values() if entry)
    logger.info("Moved %s -> %s (%d files verified by sha256)", source, copy, files)
    _remove_tree(claimed)
    return copy


def _snapshot(root: Path) -> dict[str, tuple[int, int] | None]:
    """All entries below: size and time of files, None for folders."""
    entries: dict[str, tuple[int, int] | None] = {}
    pending = [root]
    refuse_locked(root.stat(), root)
    while pending:
        folder = pending.pop()
        with os.scandir(folder) as found:
            for entry in found:
                path = Path(entry.path)
                name = path.relative_to(root).as_posix()
                if entry.is_symlink() or entry.is_junction():
                    raise OSError(f"Folders containing links cannot be moved: {name}")
                info = path.stat()
                refuse_locked(info, path)
                if entry.is_dir():
                    entries[name] = None
                    pending.append(path)
                else:
                    entries[name] = (info.st_size, info.st_mtime_ns)
    return entries


def _copy(source: Path, part: Path, entries: dict, tick: Tick):
    part.mkdir()
    folders = sorted(name for name, info in entries.items() if info is None)  # parents first
    files = [name for name, info in entries.items() if info is not None]
    for name in folders:
        (part / name).mkdir()
    for done, name in enumerate(files):
        tick(done, len(files))
        copy_verified(source / name, part / name)
    # last, as writing into a folder changes its dates; children before their parents
    for name in [*reversed(folders), ""]:
        copy_attributes(source / name, part / name)
        copy_stat(source / name, part / name)
        keep_times((source / name).stat(), part / name)


def _rename_free(part: Path, wanted: Path, rename: bool) -> Path:
    candidate = wanted
    number = 1
    while candidate.exists():
        if not rename:
            raise FileExistsError(f"There is already something at {wanted}")
        candidate = wanted.with_name(f"{wanted.name} ({number})")
        number += 1
    patiently(lambda: part.rename(candidate))
    return candidate


def _remove_tree(root: Path):
    def make_writable(function, path, error):
        os.chmod(path, os.stat(path).st_mode | stat.S_IWRITE)
        patiently(lambda: function(path))

    try:
        shutil.rmtree(root, onexc=make_writable)
    except OSError as error:
        logger.error("Could not remove %s completely, please delete it: %s", root, error)
