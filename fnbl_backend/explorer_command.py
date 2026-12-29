"""Receives the files selected in Explorer.

A command line in the registry gets a single file: Explorer starts one process for each of
them, and hides the command if more than 100 are selected. With "DelegateExecute" it starts
one COM server, and hands over the whole selection. This is this server, for one call."""

import ctypes
import logging
import sys
import time
import uuid
from ctypes import POINTER, byref, c_int, c_long, c_longlong, c_uint32, c_void_p, c_wchar_p
from pathlib import Path

CLSID = "{6F1C2B0E-5B7D-4C39-9E0B-3D1A7C5E8F42}"
TIMEOUT = 60  # seconds to wait for Explorer

S_OK = 0
E_NOTIMPL, E_NOINTERFACE, E_FAIL = (
    ctypes.c_long(code).value for code in (0x80004001, 0x80004002, 0x80004005)
)
CLASS_E_NOAGGREGATION = ctypes.c_long(0x80040110).value
SIGDN_FILESYSPATH = 0x80058000

IUNKNOWN = "{00000000-0000-0000-C000-000000000046}"
ICLASS_FACTORY = "{00000001-0000-0000-C000-000000000046}"
IEXECUTE_COMMAND = "{7F9185B0-CB92-43C5-80A9-92277A4F7B54}"
IOBJECT_WITH_SELECTION = "{1C9CD5BB-98E9-4491-A60F-31AACC72B83C}"

logger = logging.getLogger(__name__)


def _guid(text: str) -> bytes:
    return uuid.UUID(text).bytes_le


def _call(pointer: int, index: int, *args, types=()) -> int:
    """Call a method of a COM object by its place in the table of methods."""
    table = ctypes.cast(pointer, POINTER(POINTER(c_void_p)))[0]
    return ctypes.WINFUNCTYPE(c_long, c_void_p, *types)(table[index])(pointer, *args)


def _release(pointer: int):
    _call(pointer, 2)


def _paths(array: int) -> list[Path]:
    """The files of an IShellItemArray. Things without a path, like those on a phone, are left out."""
    count = c_uint32()
    if _call(array, 7, byref(count), types=[c_void_p]) != S_OK:
        return []
    paths = []
    for index in range(count.value):
        item = c_void_p()
        if _call(array, 8, index, byref(item), types=[c_uint32, c_void_p]) != S_OK:
            continue
        name = c_void_p()
        if _call(item.value, 5, SIGDN_FILESYSPATH, byref(name), types=[c_uint32, c_void_p]) == S_OK:
            paths.append(Path(ctypes.wstring_at(name.value)))
            ctypes.windll.ole32.CoTaskMemFree(name)
        _release(item.value)
    return paths


class _Object:
    """One COM object with several interfaces. It lives as long as this process, so the
    references are not counted."""

    def __init__(self, interfaces: dict[str, list[tuple]]):
        self._keep = []
        self._pointers: dict[bytes, int] = {}
        for iid, methods in interfaces.items():
            unknown = [
                (self._query, [c_void_p, c_void_p]),
                (lambda this: 2, []),
                (lambda this: 1, []),
            ]
            functions = [
                ctypes.WINFUNCTYPE(c_long, c_void_p, *types)(method)
                for method, types in unknown + methods
            ]
            table = (c_void_p * len(functions))(
                *(ctypes.cast(function, c_void_p).value for function in functions)
            )
            instance = c_void_p(ctypes.addressof(table))
            self._keep += [functions, table, instance]
            self._pointers[_guid(iid)] = ctypes.addressof(instance)
        self.pointer = next(iter(self._pointers.values()))
        self._pointers[_guid(IUNKNOWN)] = self.pointer

    def _query(self, this, iid, result) -> int:
        return self.query(iid, result)

    def query(self, iid, result) -> int:
        pointer = self._pointers.get(ctypes.string_at(iid, 16))
        ctypes.cast(result, POINTER(c_void_p))[0] = pointer
        return S_OK if pointer else E_NOINTERFACE


class _Command:
    def __init__(self):
        self.files: list[Path] = []
        self.executed = False
        ignored = lambda *args: S_OK  # noqa: E731
        self.command = _Object({
            IEXECUTE_COMMAND: [
                (ignored, [c_uint32]),  # SetKeyState
                (ignored, [c_wchar_p]),  # SetParameters
                (ignored, [c_longlong]),  # SetPosition, a POINT
                (ignored, [c_int]),  # SetShowWindow
                (ignored, [c_int]),  # SetNoShowUI
                (ignored, [c_wchar_p]),  # SetDirectory
                (self._execute, []),
            ],
            IOBJECT_WITH_SELECTION: [
                (self._set_selection, [c_void_p]),
                (lambda this, iid, result: E_NOTIMPL, [c_void_p, c_void_p]),  # GetSelection
            ],
        })
        self.factory = _Object({
            ICLASS_FACTORY: [
                (self._create, [c_void_p, c_void_p, c_void_p]),
                (ignored, [c_int]),  # LockServer
            ],
        })

    def _create(self, this, outer, iid, result) -> int:
        return CLASS_E_NOAGGREGATION if outer else self.command.query(iid, result)

    def _set_selection(self, this, array) -> int:
        try:
            self.files = _paths(array) if array else []
        except Exception:  # must not get lost in a callback
            logger.exception("Cannot read the selection of Explorer")
            return E_FAIL
        return S_OK

    def _execute(self, this) -> int:
        self.executed = True  # Explorer waits for the answer, so work on the files later
        return S_OK


def receive_files(timeout: float = TIMEOUT) -> list[Path]:
    """Wait for Explorer, which started this process, and return what is selected there."""
    if sys.platform != "win32":
        raise RuntimeError("Only for Windows")
    from ctypes import wintypes

    ole32, user32 = ctypes.windll.ole32, ctypes.windll.user32
    ole32.CoTaskMemFree.argtypes = [c_void_p]
    ole32.CoTaskMemFree.restype = None
    user32.PeekMessageW.argtypes = [
        POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT
    ]
    user32.DispatchMessageW.argtypes = [POINTER(wintypes.MSG)]
    user32.DispatchMessageW.restype = c_void_p

    # Stays initialized: Qt needs the same mode, and Explorer still holds references.
    ole32.CoInitializeEx(None, 2)  # COINIT_APARTMENTTHREADED
    command = _Command()
    receive_files.command = command  # must outlive this function
    cookie = c_uint32()
    result = ole32.CoRegisterClassObject(
        _guid(CLSID), c_void_p(command.factory.pointer), 4, 0, byref(cookie)
    )  # CLSCTX_LOCAL_SERVER, REGCLS_SINGLEUSE: each call gets its own process and window
    if result != S_OK:
        raise ctypes.WinError(result)

    message = wintypes.MSG()
    end = time.monotonic() + timeout
    while not command.executed and time.monotonic() < end:
        user32.MsgWaitForMultipleObjects(0, None, False, 1000, 0x04FF)  # QS_ALLINPUT
        while user32.PeekMessageW(byref(message), None, 0, 0, 1):
            user32.DispatchMessageW(byref(message))
    ole32.CoRevokeClassObject(cookie)
    return command.files if command.executed else []
