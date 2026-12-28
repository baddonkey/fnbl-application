import os
import stat
import sys
from pathlib import Path

import pytest

from fnbl_backend import folder_mover, mover
from fnbl_backend.content import MAX_TEXT, extract_content
from fnbl_backend.folder_mover import move_folder, undo_move_folder
from fnbl_backend.structure import Target, scan_target, visible_folders, without_folder


@pytest.fixture
def env(tmp_path):
    source, target = tmp_path / "Project", tmp_path / "target"
    (source / "sub" / "empty").mkdir(parents=True)
    target.mkdir()
    (source / "a.txt").write_text("a")
    (source / "sub" / ".hidden").write_text("h")
    (source / "sub" / "b.txt").write_text("b")
    return source, target


def content(root: Path):
    return {
        p.relative_to(root).as_posix(): p.read_text() if p.is_file() else None
        for p in root.rglob("*")
    }


def test_move_and_undo(env):
    source, target = env
    (source / "a.txt").chmod(stat.S_IREAD)
    os.utime(source / "sub", (1_000_000_000, 1_000_000_000))
    before, times = content(source), (source / "sub").stat()

    moved = move_folder(source, target)
    assert moved == target / "Project" and content(moved) == before
    assert (moved / "sub").stat().st_mtime == times.st_mtime
    if os.name == "nt":
        assert (moved / "sub").stat().st_birthtime_ns == times.st_birthtime_ns
    if sys.platform == "darwin":
        assert (moved / "sub").stat().st_birthtime == pytest.approx(times.st_birthtime, abs=0.001)
    assert os.listdir(source.parent) == ["target"]

    undo_move_folder(source, moved)
    assert content(source) == before and not list(target.iterdir())
    (source / "a.txt").chmod(stat.S_IWRITE | stat.S_IREAD)


def test_existing_folder_is_not_merged(env):
    source, target = env
    (target / "Project").mkdir()
    assert move_folder(source, target).name == "Project (1)"
    assert not list((target / "Project").iterdir())


def check_nothing_happened(source, target, before):
    assert content(source) == before
    assert not list(target.iterdir())
    assert sorted(os.listdir(source.parent)) == ["Project", "target"]


def test_damaged_copy_keeps_the_source(env, monkeypatch):
    source, target = env
    before = content(source)
    copy_file = mover.copy_file

    def damaging(a, b):
        copy_file(a, b)
        if Path(b).name == "b.txt":
            Path(b).write_text("damaged")

    monkeypatch.setattr(mover, "copy_file", damaging)
    with pytest.raises(mover.VerificationError):
        move_folder(source, target)
    check_nothing_happened(source, target, before)


def test_file_added_while_moving_keeps_the_source(env, monkeypatch):
    source, target = env
    rename_free = folder_mover._rename_free

    def adding(*args):
        (source / "new.txt").write_text("new")
        return rename_free(*args)

    monkeypatch.setattr(folder_mover, "_rename_free", adding)
    with pytest.raises(mover.VerificationError):
        move_folder(source, target)
    check_nothing_happened(source, target, content(source))
    assert (source / "new.txt").exists()


@pytest.mark.skipif(os.name != "nt", reason="open files are only locked on Windows")
def test_folder_in_use_is_kept(env):
    source, target = env
    before = content(source)
    with (source / "sub" / "b.txt").open("rb"):
        with pytest.raises(OSError, match="in use"):
            move_folder(source, target)
    check_nothing_happened(source, target, before)


def test_cancel_keeps_the_source(env):
    source, target = env
    before = content(source)

    def tick(done, total):
        if done == 2:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        move_folder(source, target, tick)
    check_nothing_happened(source, target, before)


def test_not_into_itself(env):
    source, _ = env
    with pytest.raises(ValueError):
        move_folder(source, source / "sub")


def test_llm_gets_only_names(env):
    source, _ = env
    text = extract_content(source).text
    assert "- a.txt\n- sub/b.txt" in text and ".hidden" not in text


def test_many_names_are_sampled_evenly(tmp_path):
    for folder in "abc":
        (tmp_path / folder).mkdir()
        for number in range(200):
            (tmp_path / folder / f"document number {number}.txt").touch()
    text = extract_content(tmp_path).text
    assert len(text) <= MAX_TEXT + 500
    assert all(f"- {folder}/" in text for folder in "abc")


def test_folder_itself_is_not_offered(tmp_path):
    (tmp_path / "T/a/b").mkdir(parents=True)
    (tmp_path / "T/c").mkdir()
    root = scan_target(Target("T", tmp_path / "T"))
    kept = visible_folders(without_folder([root], tmp_path / "T/a"), 100)
    assert [f.label for f in kept] == ["T", "T/c"]
    assert not without_folder([root], tmp_path)
