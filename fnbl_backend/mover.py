"""Moves files safely: copy, verify by SHA-256, and only then remove the source.

At every moment at least one complete copy exists. Existing files are never overwritten.
"""

import hashlib
import logging
import os
import shutil
import stat
import sys
import time
import uuid
from pathlib import Path
from typing import Callable

logger = logging.getLogger(__name__)


class VerificationError(OSError):
    pass


def sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def kept_folder(source: Path, folder: Path) -> str:
    """The name of the folder to recreate below `folder` when keeping the folder of
    `source`. Empty if there is nothing to recreate."""
    name = source.parent.name
    return "" if name.lower() == folder.name.lower() else name


def patiently(action: Callable[[], object], seconds: float = 3):
    """Repeat `action` while Windows refuses it: virus scanners and the search index
    open new files and folders for a moment."""
    deadline = time.monotonic() + seconds
    while True:
        try:
            return action()
        except PermissionError:
            if os.name != "nt" or time.monotonic() > deadline:
                raise
            time.sleep(0.05)


def move_file(source: Path, folder: Path, subfolder: str = "", name: str = "") -> Path:
    """Move `source` into the existing `folder` and return the new path.

    With `subfolder` it goes into this folder below, which is created if missing.
    With `name` it is renamed in the same step.
    """
    if not source.is_file():
        raise FileNotFoundError(f"File not found: {source}")
    if not folder.is_dir():
        raise NotADirectoryError(f"Folder not found: {folder}")
    name = name or source.name
    if not subfolder:
        return _safe_move(source, folder / name, rename=True)

    target = folder / subfolder
    created = not target.is_dir()
    target.mkdir(exist_ok=True)
    try:
        return _safe_move(source, target / name, rename=True)
    except BaseException:
        if created:
            remove_if_empty(target)
        raise


def remove_if_empty(folder: Path):
    try:
        folder.rmdir()  # never removes a folder with content
    except OSError as error:
        logger.info("Folder %s stays: %s", folder, error)


def undo_move(original: Path, current: Path) -> Path:
    if original.exists():
        raise FileExistsError(f"There is already a file at {original}")
    if not original.parent.is_dir():
        raise NotADirectoryError(f"Folder not found: {original.parent}")
    if not current.is_file():
        raise FileNotFoundError(f"File not found: {current}")
    return _safe_move(current, original, rename=False)


def copy_verified(source: Path, copy: Path) -> str:
    """Copy a file with its dates and compare the SHA-256. Returns the checksum."""
    before = source.stat()
    shutil.copy2(source, copy)
    _flush(copy)
    expected, actual = sha256(source), sha256(copy)
    if expected != actual:
        raise VerificationError(f"The SHA-256 of the copy differs. {source.name} was not moved.")
    shutil.copystat(source, copy)
    keep_times(before, copy)
    return expected


def rename_file(file: Path, name: str) -> Path:
    """Rename a file within its folder. Nothing is copied, so there is nothing to verify."""
    if not file.is_file():
        raise FileNotFoundError(f"File not found: {file}")
    wanted = file.with_name(name)
    candidate = wanted
    number = 1
    # The file itself is "existing" as well if only upper and lower case change.
    while candidate.exists() and not candidate.samefile(file):
        candidate = wanted.with_name(f"{wanted.stem} ({number}){wanted.suffix}")
        number += 1
    patiently(lambda: file.rename(candidate))
    logger.info("Renamed %s -> %s", file, candidate.name)
    return candidate


def undo_rename(original: Path, current: Path) -> Path:
    if not current.is_file():
        raise FileNotFoundError(f"File not found: {current}")
    if original.exists() and not original.samefile(current):
        raise FileExistsError(f"There is already a file at {original}")
    patiently(lambda: current.rename(original))
    logger.info("Undone %s -> %s", current, original)
    return original


def _safe_move(source: Path, wanted: Path, rename: bool) -> Path:
    before = source.stat()
    # An incomplete copy must never be visible under the real name.
    part = wanted.parent / f".fnbl-{uuid.uuid4().hex}.part"
    destination = None
    try:
        checksum = copy_verified(source, part)
        destination = _reserve(wanted, rename)
        patiently(lambda: os.replace(part, destination))

        after = source.stat()
        if (after.st_size, after.st_mtime_ns) != (before.st_size, before.st_mtime_ns):
            raise VerificationError("The file was changed meanwhile. It was not moved.")
        _remove(source)
    except BaseException:
        # The source is still there, so take back the copy.
        for leftover in (part, destination):
            if leftover and leftover.exists():
                try:
                    _remove(leftover)
                except OSError as error:
                    logger.error("Cannot remove the copy %s: %s", leftover, error)
        raise

    logger.info("Moved %s -> %s (sha256 %s)", source, destination, checksum)
    return destination


def _reserve(path: Path, rename: bool) -> Path:
    """Create an empty file, so nobody else can take the name."""
    candidate = path
    number = 1
    while True:
        try:
            candidate.open("xb").close()
            return candidate
        except FileExistsError:
            if not rename:
                raise
            candidate = path.with_name(f"{path.stem} ({number}){path.suffix}")
            number += 1


def _flush(path: Path):
    """Write the file to the disk, not only to the cache of the system."""
    path.chmod(path.stat().st_mode | stat.S_IWRITE)  # copystat restores the mode
    with path.open("rb+") as file:
        os.fsync(file.fileno())


def _remove(path: Path):
    try:
        path.unlink()
    except PermissionError:
        # Windows refuses to delete read-only files
        mode = path.stat().st_mode
        if mode & stat.S_IWRITE:
            raise
        path.chmod(mode | stat.S_IWRITE)
        try:
            path.unlink()
        except OSError:
            path.chmod(mode)
            raise


def keep_times(source: os.stat_result, path: Path):
    """Copies get a new creation date on Windows; keep the original one."""
    if sys.platform != "win32":
        return

    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    kernel32.SetFileTime.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(wintypes.FILETIME), wintypes.LPVOID, wintypes.LPVOID,
    ]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    # 100 ns intervals since 1601
    ticks = source.st_birthtime_ns // 100 + 116444736000000000
    created = wintypes.FILETIME(ticks & 0xFFFFFFFF, ticks >> 32)
    write_attributes, share_all, open_existing = 0x100, 0x7, 3
    backup_semantics = 0x02000000  # needed to open folders
    handle = kernel32.CreateFileW(
        str(path), write_attributes, share_all, None, open_existing, backup_semantics, None
    )
    if handle == wintypes.HANDLE(-1).value:
        logger.warning("Cannot keep the creation date of %s", path)
        return
    try:
        if not kernel32.SetFileTime(handle, ctypes.byref(created), None, None):
            logger.warning("Cannot keep the creation date of %s", path)
    finally:
        kernel32.CloseHandle(handle)
