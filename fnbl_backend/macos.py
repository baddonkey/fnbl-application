"""What is special about files on macOS. On other systems these functions do nothing."""

import ctypes
import errno
import logging
import os
import shutil
import stat
import sys
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QFileInfo

logger = logging.getLogger(__name__)

COPYFILE_XATTR = 1 << 2
ATTR_BIT_MAP_COUNT = 5
ATTR_CMN_CRTIME = 0x200
# Those set by users. macOS manages the others itself, like UF_TRACKED of files in iCloud.
KEPT_FLAGS = stat.UF_HIDDEN | stat.UF_NODUMP


class _AttrList(ctypes.Structure):
    _fields_ = [
        ("bitmapcount", ctypes.c_ushort),
        ("reserved", ctypes.c_uint16),
        ("commonattr", ctypes.c_uint32),
        ("volattr", ctypes.c_uint32),
        ("dirattr", ctypes.c_uint32),
        ("fileattr", ctypes.c_uint32),
        ("forkattr", ctypes.c_uint32),
    ]


class _TimeSpec(ctypes.Structure):
    _fields_ = [("seconds", ctypes.c_long), ("nanoseconds", ctypes.c_long)]


@lru_cache(maxsize=1)
def _system() -> ctypes.CDLL:
    library = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
    library.copyfile.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_uint32]
    library.setattrlist.argtypes = [
        ctypes.c_char_p, ctypes.POINTER(_AttrList), ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32,
    ]
    return library


def is_bundle(path: str | Path) -> bool:
    """Whether the Finder shows this folder as a single file, like "Demo.app" or "Letter.pages"."""
    if sys.platform != "darwin" or "." not in os.path.basename(path):
        return False
    return QFileInfo(str(path)).isBundle()


def refuse_locked(info: os.stat_result, path: Path):
    """Neither a file locked in the Finder nor its copy, which is locked too, can be removed."""
    if getattr(info, "st_flags", 0) & (stat.UF_IMMUTABLE | stat.SF_IMMUTABLE):
        raise PermissionError(f"{path.name} is locked. Unlock it in the Finder first")


def copy_file(source: Path, copy: Path):
    """The content, dates and mode."""
    if sys.platform == "darwin":
        shutil.copyfile(source, copy)
        copy_stat(source, copy)
    else:
        shutil.copy2(source, copy)


def copy_stat(source: Path, copy: Path):
    """The dates and the mode, on macOS also flags like "hidden".

    The shutil module copies all flags there, and fails if the drive refuses one of them,
    as network drives do with files from iCloud."""
    if sys.platform != "darwin":
        shutil.copystat(source, copy)
        return
    info = source.stat()
    os.utime(copy, ns=(info.st_atime_ns, info.st_mtime_ns))
    copy.chmod(stat.S_IMODE(info.st_mode))
    flags = info.st_flags & KEPT_FLAGS
    if flags:
        try:
            os.chflags(copy, flags)
        except OSError as error:
            logger.warning("The drive cannot store the flags of %s: %s", source, error)


def copy_attributes(source: Path, copy: Path):
    """The extended attributes: tags and comments of the Finder, resource forks ...

    The shutil module only copies them on Linux."""
    if sys.platform != "darwin":
        return
    if _system().copyfile(os.fsencode(source), os.fsencode(copy), None, COPYFILE_XATTR) == 0:
        return
    code = ctypes.get_errno()
    if code not in (errno.ENOTSUP, errno.EOPNOTSUPP):
        raise OSError(code, f"Cannot copy the tags and attributes: {os.strerror(code)}", str(source))
    logger.warning("The drive cannot store the tags and attributes of %s", source)


def set_creation_date(path: Path, birthtime: float):
    wanted = _AttrList(bitmapcount=ATTR_BIT_MAP_COUNT, commonattr=ATTR_CMN_CRTIME)
    seconds = int(birthtime // 1)
    date = _TimeSpec(seconds, int((birthtime - seconds) * 1_000_000_000))
    if _system().setattrlist(
        os.fsencode(path), ctypes.byref(wanted), ctypes.byref(date), ctypes.sizeof(date), 0
    ):
        logger.warning(
            "Cannot keep the creation date of %s: %s", path, os.strerror(ctypes.get_errno())
        )
