"""The command in the menu of the file manager. Nothing is registered for real."""

import json
import plistlib
import subprocess
import sys
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QObject
from PySide6.QtTest import QTest

from fnbl_backend import app, backend as backend_module, file_manager
from fnbl_backend.file_manager import LABEL, Explorer, Finder, Linux
from fnbl_backend.settings import Settings
from fnbl_backend.start import EXPLORER_OPTION
from tests.test_backend import env, wait  # noqa: F401
from tests.test_names_ui import visible
from tests.test_tree_ui import ui  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent
NAMES = ["plain.pdf", "with space & 'quote'.pdf", "$HOME `x` 100%.pdf", "Müller.pdf"]


# -- the files in the window


@pytest.fixture
def chosen(env):  # noqa: F811
    """Files of two folders with the same name, opened like by the file manager."""
    backend, table, _, settings, source, target = env
    (target / "a.pdf").touch()
    files = [target / "a.pdf", source / "a.pdf", source / "b.pdf"]
    backend.open_files([*files, source / "gone.pdf", target / "Tax"])
    backend.setMode("names")
    return backend, table, settings, source, target


def shown(table):
    return {table.item_at(row).path for row in range(table.rowCount())}


def test_only_the_chosen_files_are_shown(chosen):
    backend, table, settings, source, target = chosen
    assert shown(table) == {target / "a.pdf", source / "a.pdf", source / "b.pdf"}
    assert settings.mode == "locations"  # still the one for the next start

    row = table.row_of(source / "a.pdf")
    table.setNewName(row, "typed.pdf")
    backend.refresh()
    assert table.item_at(table.row_of(source / "a.pdf")).new_name == "typed.pdf"

    backend.open_folder(source)
    backend.treeNodeSelected(backend._tree.index(0, 0))
    assert shown(table) == {source / name for name in ("a.pdf", "b.pdf", "c.pdf")}


def test_rename_chosen_files_of_several_folders_and_undo(chosen):
    backend, table, _, source, target = chosen
    before = shown(table)
    for row in range(table.rowCount()):
        table.setNewName(row, "same.pdf")
    backend.rename(list(range(table.rowCount())))
    wait(backend)
    after = {target / "same.pdf", source / "same.pdf", source / "same (1).pdf"}
    assert shown(table) == after and all(path.exists() for path in after)
    backend.refresh()
    assert shown(table) == after

    backend.undo()
    wait(backend)
    assert shown(table) == before and all(path.exists() for path in before)


def test_delete_the_right_one_of_two_with_the_same_name(chosen, monkeypatch):
    backend, table, _, source, target = chosen
    asked = []
    monkeypatch.setattr(backend_module, "_move_to_trash", lambda path: asked.append(path) or True)
    backend.deleteFiles([table.pathAt(table.row_of(source / "a.pdf"))])
    assert asked == [source / "a.pdf"] and target / "a.pdf" in shown(table)


def test_all_chosen_files_are_selected(ui, tmp_path):  # noqa: F811
    files = [tmp_path / f"{number}.txt" for number in range(5)]
    for file in files:
        file.touch()
    ui.backend.open_files(files)
    QTest.qWait(400)
    table = ui.view.rootObject().findChild(QObject, "tableView")
    selection = table.property("selectionModel")
    assert len(selection.selectedRows(0)) == 5


def test_two_windows_keep_the_settings_of_each_other(tmp_path, qt_app):
    path = tmp_path / "settings.json"
    first, second = Settings(path), Settings(path)
    first.source_folder = "somewhere"
    second.saveBlacklist("cache")
    saved = json.loads(path.read_text("utf-8"))
    assert saved["sourceFolder"] == "somewhere" and saved["blacklist"] == "cache"


# -- the command line


@pytest.fixture
def started(monkeypatch, tmp_path):
    """Run main without a window, and return the files it would show."""
    opened = []
    monkeypatch.setattr(app, "setup_logging", lambda: None)
    monkeypatch.setattr(app, "DATA_DIR", tmp_path)
    monkeypatch.setattr(app, "run_gui", lambda settings, files=None: opened.append(files) or 0)

    def start(*arguments, files=None):
        monkeypatch.setattr(sys, "argv", ["fnbl-application", *map(str, arguments)])
        assert app.main(files) == 0
        return opened[-1]

    return start


def test_files_on_the_command_line(started, tmp_path, capsys):
    files = [tmp_path / name for name in NAMES]
    for file in files:
        file.touch()
    listed = tmp_path / "list.txt"
    listed.write_text("\n".join(map(str, files)), "utf-8")
    assert started("--", *files, tmp_path, tmp_path / "gone.pdf") == files
    assert started("--files-from", listed) == files
    assert started(EXPLORER_OPTION, "-Embedding", files=files) == files
    assert not started()
    for wrong in (["gone.pdf"], ["-f", files[0], files[1]]):
        with pytest.raises(SystemExit):
            started(*wrong)


# -- the registration


def test_settings_dialog_registers_only_when_changed(ui, monkeypatch):  # noqa: F811
    class Manager:
        name, calls, on = "Files", [], False

        def registered(self):
            return self.on

        def register(self):
            self.on = True
            self.calls.append("register")

        def unregister(self):
            self.on = False
            self.calls.append("unregister")

    manager = Manager()
    monkeypatch.setattr(backend_module, "file_manager", lambda: manager)
    dialog = ui.view.rootObject().findChild(QObject, "settingsDialog")

    def accept(checked):
        dialog.metaObject().invokeMethod(dialog, "open")
        QTest.qWait(400)
        box = visible(ui, "commandBox")[0]
        assert "Files" in box.property("text")
        box.setProperty("checked", checked)
        dialog.metaObject().invokeMethod(dialog, "accept")
        QTest.qWait(400)

    for checked in (False, True, True, False):
        accept(checked)
    assert manager.calls == ["register", "unregister"]


@pytest.fixture
def home(monkeypatch, tmp_path):
    """The command prints what it gets instead of starting FNBL."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setattr(file_manager.shutil, "which", lambda program: program)
    monkeypatch.setattr(Finder, "_changed", staticmethod(lambda: None))
    out = tmp_path / "out put.txt"
    code = f"import sys; open({str(out)!r}, 'w', encoding='utf-8').write(repr((sys.argv[1:], sys.stdin.read())))"
    monkeypatch.setattr(file_manager, "start_command", lambda: [sys.executable, "-c", code])
    return tmp_path, out


@pytest.mark.parametrize("manager", [Linux(), Finder()])
def test_register_and_unregister_files(home, manager, monkeypatch):
    if sys.platform == "win32":
        monkeypatch.setattr(file_manager, "LABEL", LABEL.replace(":", ""))  # not valid there
    folder, _ = home
    assert not manager.registered()
    manager.register()
    assert manager.registered() and len(manager.entries()) == (4 if manager.name != "Finder" else 2)
    next(iter(manager.entries())).write_text("of an older version")
    assert not manager.registered()
    manager.unregister()
    assert not [path for path in folder.rglob("*") if path.is_file()]
    manager.unregister()  # nothing there


def result(out: Path):
    for _ in range(100):
        if out.exists() and out.read_text("utf-8"):
            return eval(out.read_text("utf-8"))
        time.sleep(0.1)
    raise AssertionError("The command was not started")


@pytest.mark.skipif(sys.platform == "win32", reason="Linux and macOS")
def test_scripts_pass_all_files(home):
    folder, out = home
    files = [f"/x/{name}" for name in NAMES] * 500
    Linux().register()
    script = folder / ".local/share/nautilus/scripts" / LABEL
    subprocess.run([script, *files], check=True, stdin=subprocess.DEVNULL)
    assert result(out)[0] == ["--", *files]

    out.unlink()
    Finder().register()
    workflow = plistlib.loads(next(folder.rglob("document.wflow")).read_bytes())
    script = workflow["actions"][0]["action"]["ActionParameters"]["COMMAND_STRING"]
    subprocess.run(["/bin/sh", "-c", script], input="\n".join(files).encode(), check=True)
    assert result(out) == (["--files-from", "-"], "\n".join(files) + "\n")


def test_quoting_for_desktop_entries(monkeypatch):
    monkeypatch.setattr(file_manager, "start_command", lambda: ["/a b/python", '/50%/"$x"/start.py'])
    assert file_manager._desktop_exec() == r'"/a b/python" "/50%%/\\"\\$x\\"/start.py" -- %F'


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS")
def test_macos_accepts_the_quick_action(home):
    Finder().register()
    for path in Finder().entries():
        subprocess.run(["plutil", "-lint", path], check=True)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows")
def test_register_and_unregister_in_the_registry(monkeypatch):
    import winreg

    test_key = r"Software\FNBL-Test"
    monkeypatch.setattr(file_manager, "VERB_KEY", rf"{test_key}\Verb")
    monkeypatch.setattr(file_manager, "CLSID_KEY", rf"{test_key}\Class")
    monkeypatch.setattr(Explorer, "_changed", staticmethod(lambda: None))
    explorer = Explorer()
    try:
        assert not explorer.registered()
        explorer.register()
        assert explorer.registered()
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"{test_key}\Verb") as verb:
            assert winreg.QueryValueEx(verb, "")[0] == LABEL
            assert Path(winreg.QueryValueEx(verb, "Icon")[0]).is_file()
        monkeypatch.setattr(file_manager, "start_command", lambda: ["C:/elsewhere.exe"])
        assert not explorer.registered()
    finally:
        explorer.unregister()
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, test_key) as key:
            left = winreg.QueryInfoKey(key)[0]
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, test_key)
    assert left == 0


@pytest.mark.skipif(sys.platform != "win32", reason="Windows")
def test_receive_a_large_selection_like_from_explorer(tmp_path):
    """Calls the COM server from another process, the way Explorer does."""
    import ctypes
    from ctypes import byref, c_uint32, c_void_p

    from fnbl_backend import explorer_command as com

    files = [tmp_path / f"{number} Müller & Söhne.txt" for number in range(300)]
    for file in files:
        file.touch()
    code = (
        "import sys; sys.stdout.reconfigure(encoding='utf-8')\n"
        "from fnbl_backend.explorer_command import receive_files\n"
        "print(*receive_files(30), sep='\\n', flush=True)\n"
        "import os; os._exit(0)"
    )
    server = subprocess.Popen([sys.executable, "-c", code], cwd=ROOT, stdout=subprocess.PIPE)
    ole32, shell32 = ctypes.windll.ole32, ctypes.windll.shell32
    ole32.CoInitializeEx(None, 2)
    command = c_void_p()
    for _ in range(100):  # until the server is ready
        outcome = ole32.CoCreateInstance(
            com._guid(com.CLSID), None, 4, com._guid(com.IOBJECT_WITH_SELECTION), byref(command)
        )
        if outcome == 0:
            break
        time.sleep(0.1)
    assert outcome == 0

    ids = (c_void_p * len(files))()
    for index, file in enumerate(files):
        pointer = c_void_p()
        assert shell32.SHParseDisplayName(str(file), None, byref(pointer), 0, None) == 0
        ids[index] = pointer
    array = c_void_p()
    assert shell32.SHCreateShellItemArrayFromIDLists(c_uint32(len(files)), ids, byref(array)) == 0
    assert com._call(command.value, 3, array, types=[c_void_p]) == 0

    execute = c_void_p()
    iid = com._guid(com.IEXECUTE_COMMAND)
    assert com._call(command.value, 0, iid, byref(execute), types=[ctypes.c_char_p, c_void_p]) == 0
    assert com._call(execute.value, 9) == 0
    output = server.communicate(timeout=30)[0].decode("utf-8")
    assert output.splitlines() == [str(file) for file in files]
