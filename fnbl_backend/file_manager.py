"""Adds the command "FNBL: File Needs a Better Name" to the menu of the file manager, only for
the current user. It always gets all selected files at once.

Windows: Explorer. Linux: GNOME Files, Dolphin, Nemo and Caja. macOS: Finder."""

import os
import plistlib
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from fnbl_backend.explorer_command import CLSID
from fnbl_backend.start import EXPLORER_OPTION

LABEL = "FNBL: File Needs a Better Name"
PACKAGE = Path(__file__).resolve().parent
ICONS = PACKAGE.parent / "FnblApp" / "app-icons"
COMPILED = "__compiled__" in globals()  # by pyside6-deploy

VERB_KEY = r"Software\Classes\*\shell\FNBL.Rename"  # * are all files, but no folders
CLSID_KEY = rf"Software\Classes\CLSID\{CLSID}"


def start_command() -> list[str]:
    """How to start this FNBL again."""
    if COMPILED:
        return [str(Path(sys.argv[0]).resolve())]
    python = Path(sys.executable)
    without_console = python.with_name("pythonw.exe")
    if sys.platform == "win32" and without_console.is_file():
        python = without_console
    return [str(python), str(PACKAGE / "start.py")]


def file_manager():
    """The integration for this system, None if there is none."""
    if sys.platform == "win32":
        return Explorer()
    if sys.platform == "darwin":
        return Finder()
    linux = Linux()
    return linux if linux.entries() else None


class Explorer:
    name = "Explorer"

    @staticmethod
    def _command() -> str:
        return subprocess.list2cmdline([*start_command(), EXPLORER_OPTION])

    def registered(self) -> bool:
        """False as well if the command starts another FNBL, or one which was moved."""
        import winreg

        def value(key: str, name: str = "") -> str:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as opened:
                return winreg.QueryValueEx(opened, name)[0]

        try:
            return (
                value(rf"{VERB_KEY}\command", "DelegateExecute") == CLSID
                and value(rf"{CLSID_KEY}\LocalServer32") == self._command()
            )
        except OSError:
            return False

    def register(self):
        import winreg

        def write(key: str, **values: str):
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as created:
                for name, value in values.items():
                    winreg.SetValueEx(created, name.strip("_"), 0, winreg.REG_SZ, value)

        icon = start_command()[0] if COMPILED else str(ICONS / "AppIcon.ico")
        write(CLSID_KEY, _=LABEL)
        write(rf"{CLSID_KEY}\LocalServer32", _=self._command())
        # Player: also for more than 15 files
        write(VERB_KEY, _=LABEL, Icon=icon, MultiSelectModel="Player")
        write(rf"{VERB_KEY}\command", DelegateExecute=CLSID)
        self._changed()

    def unregister(self):
        import winreg

        for key in (rf"{VERB_KEY}\command", VERB_KEY, rf"{CLSID_KEY}\LocalServer32", CLSID_KEY):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
            except FileNotFoundError:
                pass
        self._changed()

    @staticmethod
    def _changed():
        import ctypes

        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)  # SHCNE_ASSOCCHANGED


class Files:
    """A command which consists of files in the home folder."""

    name = ""

    def entries(self) -> dict[Path, bytes]:
        raise NotImplementedError

    def registered(self) -> bool:
        try:
            return all(path.read_bytes() == content for path, content in self.entries().items())
        except OSError:
            return False

    def register(self):
        for path, content in self.entries().items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            path.chmod(0o755)  # Dolphin and GNOME Files ignore them otherwise

    def unregister(self):
        for path in self.entries():
            path.unlink(missing_ok=True)


class Linux(Files):
    """Every known file manager which is installed."""

    @property
    def name(self) -> str:
        return ", ".join(name for name, _, _ in self._installed())

    def entries(self) -> dict[Path, bytes]:
        return {path: text.encode() for _, path, text in self._installed()}

    @staticmethod
    def _installed() -> list[tuple[str, Path, str]]:
        data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
        config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        script = f'#!/bin/sh\nexec {shlex.join(start_command())} -- "$@"\n'
        known = [
            ("nautilus", "GNOME Files", data / "nautilus/scripts" / LABEL, script),
            ("caja", "Caja", config / "caja/scripts" / LABEL, script),
            ("dolphin", "Dolphin", data / "kio/servicemenus/fnbl-rename.desktop", _dolphin()),
            ("nemo", "Nemo", data / "nemo/actions/fnbl-rename.nemo_action", _nemo()),
        ]
        return [(name, path, text) for program, name, path, text in known if shutil.which(program)]


def _desktop_exec() -> str:
    """Quoted as the specification for desktop entries wants it."""

    def quoted(argument: str) -> str:
        for character in '\\"`$':
            argument = argument.replace(character, "\\" + character)
        # once more, as it is a string value of the file
        return '"' + argument.replace("\\", "\\\\").replace("%", "%%") + '"'

    return " ".join(quoted(argument) for argument in start_command()) + " -- %F"


def _dolphin() -> str:
    return f"""[Desktop Entry]
Type=Service
X-KDE-ServiceTypes=KonqPopupMenu/Plugin
MimeType=application/octet-stream;
Actions=FnblRename;
X-KDE-Priority=TopLevel

[Desktop Action FnblRename]
Name={LABEL}
Icon={ICONS / "AppIcon.png"}
Exec={_desktop_exec()}
"""


def _nemo() -> str:
    return f"""[Nemo Action]
Active=true
Name={LABEL}
Comment=Suggest better names for the selected files
Exec={_desktop_exec()}
Icon-Name=edit-rename
Selection=notnone
Extensions=nodirs;
"""


class Finder(Files):
    """A quick action, as Automator would create it."""

    name = "Finder"

    @property
    def _folder(self) -> Path:
        # Finder shows this name, and cannot show a colon
        return Path.home() / "Library/Services" / f"{LABEL.replace(':', '')}.workflow"

    @staticmethod
    def script() -> str:
        # The files come line by line, as there may be too many for a command line.
        # In the background, or the menu bar would show a running action until FNBL is closed.
        command = shlex.join([*start_command(), "--files-from", "-"])
        return f"files=$(cat)\nprintf '%s\\n' \"$files\" | nohup {command} >/dev/null 2>&1 &\n"

    def entries(self) -> dict[Path, bytes]:
        info = {
            "NSServices": [{
                "NSMenuItem": {"default": LABEL},
                "NSMessage": "runWorkflowAsService",
                "NSRequiredContext": {"NSApplicationIdentifier": "com.apple.finder"},
                "NSSendFileTypes": ["public.data"],  # files, but no folders
            }]
        }
        strings = {"Container": "List", "Types": ["com.apple.cocoa.string"]}
        workflow = {
            "AMApplicationBuild": "523",
            "AMApplicationVersion": "2.10",
            "AMDocumentVersion": "2",
            "actions": [{
                "action": {
                    "AMAccepts": {**strings, "Optional": True},
                    "AMActionVersion": "2.0.3",
                    "AMApplication": ["Automator"],
                    "AMProvides": strings,
                    "ActionBundlePath": "/System/Library/Automator/Run Shell Script.action",
                    "ActionName": "Run Shell Script",
                    "ActionParameters": {
                        "COMMAND_STRING": self.script(),
                        "CheckedForUserDefaultShell": True,
                        "inputMethod": 0,  # the files as standard input
                        "shell": "/bin/sh",
                        "source": "",
                    },
                    "BundleIdentifier": "com.apple.RunShellScript",
                    "CFBundleVersion": "2.0.3",
                    "CanShowSelectedItemsWhenRun": False,
                    "CanShowWhenRun": True,
                    "Category": ["AMCategoryUtilities"],
                    "Class Name": "RunShellScriptAction",
                    "InputUUID": "0E0A7C52-6B1F-4C0B-8E0D-6B3E5C1F2A01",
                    "OutputUUID": "0E0A7C52-6B1F-4C0B-8E0D-6B3E5C1F2A02",
                    "UUID": "0E0A7C52-6B1F-4C0B-8E0D-6B3E5C1F2A03",
                    "UnlocalizedApplications": ["Automator"],
                },
                "isViewVisible": True,
            }],
            "connectors": {},
            "workflowMetaData": {
                "serviceApplicationBundleID": "com.apple.finder",
                "serviceApplicationPath": "/System/Library/CoreServices/Finder.app",
                "serviceInputTypeIdentifier": "com.apple.Automator.fileSystemObject",
                "serviceOutputTypeIdentifier": "com.apple.Automator.nothing",
                "serviceProcessesInput": 0,
                "workflowTypeIdentifier": "com.apple.Automator.servicesMenu",
            },
        }
        contents = self._folder / "Contents"
        return {
            contents / "Info.plist": plistlib.dumps(info),
            contents / "document.wflow": plistlib.dumps(workflow),
        }

    def register(self):
        super().register()
        self._changed()

    def unregister(self):
        super().unregister()
        for folder in (self._folder / "Contents", self._folder):
            try:
                folder.rmdir()
            except OSError:  # not there, or it contains something else
                pass
        self._changed()

    @staticmethod
    def _changed():
        """Let macOS read the services again."""
        try:
            subprocess.run(["/System/Library/CoreServices/pbs", "-update"], timeout=20, check=False)
        except (OSError, subprocess.TimeoutExpired):
            pass  # it does so by itself later
