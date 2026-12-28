import errno
import os
import stat
import subprocess
import sys

import pytest

from fnbl_backend import macos, mover
from fnbl_backend.file_table import FileTableModel
from fnbl_backend.folder_mover import move_folder, undo_move_folder
from fnbl_backend.mover import move_file, undo_move
from fnbl_backend.structure import Target, scan_target
from fnbl_backend.structure_cache import StructureCache
from fnbl_backend.treemodel import TreeModel
from tests.test_backend import env  # noqa: F401

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="macOS")

TAGS, FORK = "com.apple.metadata:_kMDItemUserTags", "com.apple.ResourceFork"
UF_TRACKED = 0x40
CREATED, CHANGED = 1_500_000_000, 1_700_000_000


def mark(path):
    """Give it a tag, and different dates of creation and change."""
    subprocess.run(["xattr", "-w", TAGS, "Red", path], check=True)
    if path.is_file():
        subprocess.run(["xattr", "-w", FORK, "fork", path], check=True)
    os.utime(path, (CREATED, CREATED))  # an older change takes the creation date with it
    os.utime(path, (CHANGED, CHANGED))


def check(path):
    names = [TAGS, FORK] if path.is_file() else [TAGS]
    values = [
        subprocess.run(["xattr", "-p", name, path], capture_output=True, text=True).stdout.strip()
        for name in names
    ]
    assert values == ["Red", "fork"][: len(names)]
    assert (path.stat().st_birthtime, path.stat().st_mtime) == (CREATED, CHANGED)


@pytest.fixture
def folders(tmp_path):
    source, target = tmp_path / "Project", tmp_path / "target"
    (source / "sub").mkdir(parents=True)
    target.mkdir()
    (source / "sub" / "a.txt").write_text("a")
    return source, target


@pytest.mark.parametrize("mode", [0o644, 0o444])
def test_file_keeps_tags_and_dates(folders, mode):
    source, target = folders
    file = source / "sub" / "a.txt"
    mark(file)
    file.chmod(mode)
    moved = move_file(file, target)
    check(moved)
    assert stat.S_IMODE(moved.stat().st_mode) == mode
    undo_move(file, moved)
    check(file)


def test_folder_keeps_tags_and_dates(folders):
    source, target = folders
    paths = ["sub/a.txt", "sub", "."]
    for name in paths:
        mark(source / name)
    moved = move_folder(source, target)
    for name in paths:
        check(moved / name)
    undo_move_folder(source, moved)
    for name in paths:
        check(source / name)


def test_file_stays_if_the_tags_cannot_be_copied(folders, monkeypatch):
    source, target = folders

    def failing(*args):
        raise OSError("no tags")

    monkeypatch.setattr(mover, "copy_attributes", failing)
    with pytest.raises(OSError, match="no tags"):
        move_file(source / "sub" / "a.txt", target)
    assert (source / "sub" / "a.txt").read_text() == "a" and not list(target.iterdir())


def test_flags_of_icloud_do_not_stop_a_move(folders, monkeypatch):
    """Network drives refuse UF_TRACKED with "Invalid argument"."""
    source, target = folders
    file = source / "sub" / "a.txt"
    for path in (file, source / "sub"):
        os.chflags(path, stat.UF_HIDDEN | UF_TRACKED)
        assert path.stat().st_flags & UF_TRACKED
    chflags = os.chflags

    def refusing(path, flags, **options):
        if flags & UF_TRACKED:
            raise OSError(errno.EINVAL, "Invalid argument", str(path))
        chflags(path, flags, **options)

    monkeypatch.setattr(os, "chflags", refusing)
    moved = move_folder(source, target)
    for path in (moved / "sub" / "a.txt", moved / "sub"):
        assert path.stat().st_flags & stat.UF_HIDDEN
    assert move_file(moved / "sub" / "a.txt", target).read_text() == "a"


def test_drive_without_flags(folders, monkeypatch):
    source, target = folders
    file = source / "sub" / "a.txt"
    os.chflags(file, stat.UF_HIDDEN)

    def refusing(*args, **options):
        raise OSError(errno.EINVAL, "Invalid argument")

    monkeypatch.setattr(os, "chflags", refusing)
    assert move_file(file, target).read_text() == "a"


@pytest.mark.parametrize("locked", ["sub/a.txt", "sub", "."])
def test_locked_files_are_refused_and_leave_nothing_behind(folders, locked):
    source, target = folders
    os.chflags(source / locked, stat.UF_IMMUTABLE)
    try:
        with pytest.raises(PermissionError, match="is locked"):
            move_folder(source, target)
        if locked == "sub/a.txt":
            with pytest.raises(PermissionError, match="is locked"):
                move_file(source / locked, target)
        assert not list(target.iterdir()) and (source / "sub" / "a.txt").exists()
    finally:
        os.chflags(source / locked, 0)


def test_only_bundles_are_bundles(tmp_path):
    for name in ("Demo.app", "2024.05 Invoices", "plain"):
        (tmp_path / name).mkdir()
    (tmp_path / "file.app").touch()
    assert [p.name for p in sorted(tmp_path.iterdir()) if macos.is_bundle(p)] == ["Demo.app"]


def test_bundles_are_never_a_location(tmp_path, qt_app):
    root = tmp_path / "Records"
    (root / "Demo.app" / "Contents").mkdir(parents=True)
    (root / "Tax").mkdir()
    target = Target("Records", root)
    assert [folder.label for folder in scan_target(target).children] == ["Records/Tax"]

    cache = StructureCache(tmp_path / "structures")
    cache.refresh(target)
    cache.add_tree(root / "Demo.app")  # as after moving it there
    assert cache.get(root).folders == ["Tax"]

    tree = TreeModel()
    node = tree.add_node(tree.invisibleRootItem(), "Records", str(root))
    tree.load_children(node.index())
    assert [node.child(row).text() for row in range(node.rowCount())] == ["Tax"]

    table = FileTableModel()
    table.reload(root)  # still listed, to move it as a whole
    assert [table.filenameAt(row) for row in range(table.rowCount())] == ["Demo.app", "Tax"]


def test_double_click_opens_a_bundle_as_a_document(env, monkeypatch):  # noqa: F811
    backend, table, _, _, source, _ = env
    (source / "Demo.app").mkdir()
    backend.refresh()
    browsed, opened = [], []
    backend.folderOpened.connect(browsed.append)
    monkeypatch.setattr(
        "fnbl_backend.backend.QDesktopServices.openUrl", lambda url: opened.append(url.toLocalFile())
    )
    backend.openFile(0)
    assert not browsed and [os.path.basename(path.rstrip("/")) for path in opened] == ["Demo.app"]
