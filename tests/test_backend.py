import time

import pytest
from PySide6.QtCore import QUrl
from PySide6.QtTest import QTest

from fnbl_backend.backend import Backend
from fnbl_backend.file_table import FileTableModel
from fnbl_backend.locator import Suggestion
from fnbl_backend.settings import Settings
from fnbl_backend.structure import Folder
from fnbl_backend.structure_cache import StructureCache
from fnbl_backend.target_model import TargetModel
from fnbl_backend.treemodel import TreeModel


@pytest.fixture
def env(tmp_path, qt_app):
    source, target = tmp_path / "source", tmp_path / "Records"
    source.mkdir()
    (target / "Tax").mkdir(parents=True)
    for name in ("a.pdf", "b.pdf", "c.pdf"):
        (source / name).touch()

    settings = Settings(tmp_path / "settings.json")
    targets = TargetModel(settings, StructureCache(tmp_path / "structures"))
    targets.add(QUrl.fromLocalFile(str(target)))
    tree, table = TreeModel(), FileTableModel()
    backend = Backend(tree, table, targets, settings)
    backend.open_folder(source)
    backend.treeNodeSelected(tree.index(0, 0))
    return backend, table, targets, settings, source, target


def wait(backend):
    for _ in range(1000):
        if not backend.running:
            return
        QTest.qWait(0)
        time.sleep(0.01)  # qWait keeps the GIL and would starve the worker
    raise AssertionError("The worker did not finish")


def test_failed_move_keeps_file_and_suggestion(env):
    backend, table, _, _, source, target = env
    backend._suggested(source / "a.pdf", Suggestion(Folder("Records/Tax", target / "Tax"), "r"))
    (target / "Tax").rmdir()
    backend.move([0])
    wait(backend)
    item = table.item_at(0)
    assert item.failed and item.destination and (source / "a.pdf").exists()
    assert not backend.canUndo


def test_move_several_and_undo(env):
    backend, table, _, _, source, target = env
    tax = Folder("Records/Tax", target / "Tax")
    backend._suggested(source / "a.pdf", Suggestion(tax, "r"))
    backend._suggested(source / "c.pdf", Suggestion(tax, "r"))
    backend.move([0, 1, 2])  # b.pdf has no suggestion and stays
    wait(backend)

    assert table.rowCount() == 1 and table.filenameAt(0) == "b.pdf"
    assert sorted(p.name for p in (target / "Tax").iterdir()) == ["a.pdf", "c.pdf"]

    backend.undo()
    wait(backend)
    assert table.rowCount() == 3 and not list((target / "Tax").iterdir())
    assert not backend.canUndo


def test_accept_renames_and_moves_in_one_step(env):
    backend, table, _, _, source, target = env
    (target / "Tax" / "new.pdf").write_text("already there")
    tax = Folder("Records/Tax", target / "Tax")
    backend._suggested(source / "a.pdf", Suggestion(tax, "r"))
    backend._name_suggested(source / "a.pdf", "new.pdf")
    backend._name_suggested(source / "b.pdf", "only-renamed.pdf")
    backend._suggested(source / "c.pdf", Suggestion(tax, "r"))
    before = {path.name: path.read_bytes() for path in source.iterdir()}
    backend.accept([0, 1, 2])
    wait(backend)

    names = sorted(p.name for p in (target / "Tax").iterdir())
    assert names == ["c.pdf", "new (1).pdf", "new.pdf"]
    assert (target / "Tax" / "new.pdf").read_text() == "already there"
    assert [p.name for p in source.iterdir()] == ["only-renamed.pdf"]

    backend.undo()
    wait(backend)
    assert {path.name: path.read_bytes() for path in source.iterdir()} == before
    assert not backend.canUndo


def test_accept_with_an_invalid_name_does_nothing(env):
    backend, table, _, _, source, target = env
    backend._suggested(source / "a.pdf", Suggestion(Folder("Records/Tax", target / "Tax"), "r"))
    table.setNewName(0, "???")
    backend.accept([0])
    assert not backend.running and table.item_at(0).name_failed and (source / "a.pdf").exists()


def test_filters_hide_files_but_keep_their_hints(env):
    backend, table, _, _, source, target = env
    table.setHint(1, "for b")
    table.setNameFilter("A.pd")
    assert table.rowCount() == 1 and table.filenameAt(0) == "a.pdf"
    table.setNameFilter("")
    table.toggleType("PNG")
    assert table.rowCount() == 0 and table.totalCount == 3
    table.toggleType("PDF")
    assert table.rowCount() == 3 and table.item_at(1).hint == "for b"


def test_file_already_in_place_is_not_movable(env):
    backend, table, _, _, source, _ = env
    backend._suggested(source / "a.pdf", Suggestion(Folder("X", source), "r"))
    assert table.item_at(0).destination is None


def test_manual_location_has_to_be_inside_a_target(env, tmp_path):
    backend, table, _, _, _, target = env
    backend.chooseLocation(0, QUrl.fromLocalFile(str(tmp_path)))
    assert table.item_at(0).destination is None
    backend.chooseLocation(0, QUrl.fromLocalFile(str(target / "Tax")))
    assert table.item_at(0).location == "Records/Tax"


def test_targets_are_persisted_with_unique_names(env, tmp_path):
    _, _, targets, settings, _, _ = env
    other = tmp_path / "other" / "Records"
    other.mkdir(parents=True)
    targets.add(QUrl.fromLocalFile(str(other)))
    targets.add(QUrl.fromLocalFile(str(other)))  # ignored
    targets.edit(1, "Records", "company files")

    loaded = Settings(tmp_path / "settings.json").targets
    assert [t.name for t in loaded] == ["Records", "Records (2)"]
    assert loaded[1].description == "company files"


def test_keep_folder_creates_it_and_undo_removes_it(env):
    backend, table, _, _, source, target = env
    tax = Folder("Records/Tax", target / "Tax")
    for name in ("a.pdf", "b.pdf"):
        backend._suggested(source / name, Suggestion(tax, "r"))
    backend.keepFolder([0, 1], True)
    assert table.data(table.index(0, 3)) == "Records/Tax/source"

    backend.move([0, 1])
    wait(backend)
    kept = target / "Tax" / "source"
    assert sorted(p.name for p in kept.iterdir()) == ["a.pdf", "b.pdf"]

    backend.undo()
    wait(backend)
    assert (source / "a.pdf").exists() and (source / "b.pdf").exists()
    assert not kept.exists() and (target / "Tax").is_dir()


def test_undo_keeps_a_folder_which_existed_before(env):
    backend, _, _, _, source, target = env
    kept = target / "Tax" / "source"
    kept.mkdir()
    backend._suggested(source / "a.pdf", Suggestion(Folder("Records/Tax", target / "Tax"), "r"))
    backend.keepFolder([0], True)
    backend.move([0])
    wait(backend)
    backend.undo()
    wait(backend)
    assert kept.is_dir()


def test_keep_folder_does_not_nest_or_move_in_place(env):
    backend, table, _, _, source, target = env
    same = target / "source"
    same.mkdir()
    backend._suggested(source / "a.pdf", Suggestion(Folder("Records/source", same), "r"))
    assert not table.item_at(0).can_keep_folder

    # source is below its own parent already
    backend._suggested(source / "b.pdf", Suggestion(Folder("P", source.parent), "r"))
    assert table.item_at(1).movable
    backend.keepFolder([1], True)
    assert not table.item_at(1).movable


def test_target_is_read_when_added_and_on_refresh(env, tmp_path):
    backend, _, targets, _, _, target = env
    other = tmp_path / "Other"
    (other / "x").mkdir(parents=True)
    targets.add(QUrl.fromLocalFile(str(other)))
    wait(backend)
    assert targets.cache.get(other).folders == ["x"]
    assert targets.cache.get(target) is None  # added before the backend existed

    (other / "y").mkdir()
    backend.refreshTarget(1)
    wait(backend)
    assert sorted(targets.cache.get(other).folders) == ["x", "y"]

    backend.refreshAllTargets()
    wait(backend)
    assert targets.cache.get(target).folders == ["Tax"]


def test_failed_refresh_keeps_the_known_structure(env):
    backend, _, targets, _, _, target = env
    backend.refreshAllTargets()
    wait(backend)
    target.rename(target.with_name("gone"))
    backend.refreshAllTargets()
    wait(backend)
    assert targets.cache.get(target).folders == ["Tax"]
    assert "not available" in targets.data(targets.index(0), targets.ErrorRole)


def test_kept_folder_is_known_without_refresh(env):
    backend, _, targets, _, source, target = env
    backend.refreshAllTargets()
    wait(backend)
    backend._suggested(source / "a.pdf", Suggestion(Folder("Records/Tax", target / "Tax"), "r"))
    backend.keepFolder([0], True)
    backend.move([0])
    wait(backend)
    assert targets.cache.get(target).folders == ["Tax", "Tax/source"]
    backend.undo()
    wait(backend)
    assert targets.cache.get(target).folders == ["Tax"]


def test_move_whole_folder_and_undo(env):
    backend, table, targets, _, source, target = env
    (source / "Project" / "sub").mkdir(parents=True)
    (source / "Project" / "sub" / "x.txt").write_text("x")
    backend.refresh()
    backend.refreshAllTargets()
    wait(backend)
    item = table.item_at(0)
    assert item.is_folder and item.path.name == "Project" and table.rowCount() == 4
    assert backend._tree.find(item.path)

    tax = Folder("Records/Tax", target / "Tax")
    backend._suggested(item.path, Suggestion(tax, "r"))
    assert not item.can_keep_folder
    backend.move([0])
    wait(backend)
    assert (target / "Tax/Project/sub/x.txt").read_text() == "x"
    assert not item.path.exists() and table.rowCount() == 3
    assert backend._tree.find(item.path) is None
    assert targets.cache.get(target).folders == ["Tax", "Tax/Project", "Tax/Project/sub"]

    backend.undo()
    wait(backend)
    assert (source / "Project/sub/x.txt").read_text() == "x"
    assert table.rowCount() == 4 and backend._tree.find(item.path)
    assert targets.cache.get(target).folders == ["Tax"]


def test_folder_cannot_go_into_itself(env, tmp_path):
    backend, table, targets, _, _, target = env
    backend.open_folder(tmp_path)
    backend.treeNodeSelected(backend._tree.index(0, 0))
    row = table.row_of(target)
    backend.chooseLocation(row, QUrl.fromLocalFile(str(target / "Tax")))
    assert table.item_at(row).destination is None


def test_rename_keeps_the_location_and_undo_is_in_order(env):
    backend, table, _, _, source, target = env
    tax = Folder("Records/Tax", target / "Tax")
    backend._suggested(source / "a.pdf", Suggestion(tax, "r"))
    backend.setMode("names")
    backend._name_suggested(source / "a.pdf", "better.pdf")
    backend.rename([0, 1])  # b.pdf has no new name
    wait(backend)
    item = table.item_at(0)
    assert item.path == source / "better.pdf" and item.path.exists()
    assert item.location == "Records/Tax" and not item.renamable
    assert backend.undoText == "Undo Rename"

    backend.setMode("locations")
    backend.move([0])
    wait(backend)
    assert (target / "Tax" / "better.pdf").exists() and backend.undoText == "Undo Move"

    backend.undo()
    wait(backend)
    assert (source / "better.pdf").exists() and backend.undoText == "Undo Rename"
    backend.undo()
    wait(backend)
    assert (source / "a.pdf").exists() and not backend.canUndo


def test_modes_do_not_mix(env):
    backend, table, _, _, source, target = env
    backend._suggested(source / "a.pdf", Suggestion(Folder("Records/Tax", target / "Tax"), "r"))
    table.setHint(0, "for the location")
    backend.setMode("names")
    table.setHint(0, "for the name")
    backend._name_suggested(source / "a.pdf", "better.pdf")
    item = table.item_at(0)
    assert (item.hint, item.name_hint) == ("for the location", "for the name")

    backend.setMode("locations")
    backend.discard(0)
    assert item.destination is None and item.new_name == "better.pdf"
    # moving ignores the open name
    backend._suggested(source / "a.pdf", Suggestion(Folder("Records/Tax", target / "Tax"), "r"))
    backend.move([0])
    wait(backend)
    assert (target / "Tax" / "a.pdf").exists()


def test_undo_of_renames_where_names_are_reused(env):
    backend, table, _, _, source, _ = env
    for name in "abc":
        (source / f"{name}.pdf").write_text(name)
    backend.setMode("names")
    backend._name_suggested(source / "a.pdf", "x.pdf")
    backend._name_suggested(source / "b.pdf", "a.pdf")
    backend.rename([0, 1])
    wait(backend)
    assert (source / "a.pdf").read_text() == "b"
    backend.undo()
    wait(backend)
    assert [(source / f"{n}.pdf").read_text() for n in "abc"] == ["a", "b", "c"]


def test_folders_are_not_renamed(env):
    backend, table, _, _, source, _ = env
    (source / "Project").mkdir()
    backend.refresh()
    backend.setMode("names")
    table.setNewName(0, "Other")
    backend.rename([0])
    assert not table.item_at(0).renamable and not backend.running
    backend.suggest([0])
    assert not backend.running and "Folders" in backend.message


def test_invalid_typed_name_is_reported(env):
    backend, table, _, _, source, _ = env
    backend.setMode("names")
    table.setNewName(0, "???")
    backend.rename([0])
    assert table.item_at(0).name_failed and (source / "a.pdf").exists()


def test_levels_are_saved_and_shown(env, tmp_path):
    backend, _, targets, _, _, target = env
    (target / "Tax" / "2024").mkdir()
    backend.refreshAllTargets()
    wait(backend)
    assert targets.data(targets.index(0), targets.LevelsRole) == 5
    targets.setLevels(0, 1)
    targets.edit(0, "Renamed", "")  # must not reset the levels
    assert Settings(tmp_path / "settings.json").targets[0].levels == 1
    text = targets.data(targets.index(0), targets.StructureRole)
    assert text.startswith("1 of 2 subfolders used")


def test_targets_saved_by_older_versions_get_the_default_levels(tmp_path, qt_app):
    path = tmp_path / "old.json"
    path.write_text('{"targets": [{"name": "W", "path": "Z:/Wiki", "description": ""}]}')
    assert Settings(path).targets[0].levels == 5
