from dataclasses import replace

import pytest

from fnbl_backend import structure_cache
from fnbl_backend.structure import DEFAULT_BLACKLIST, Target, scan_target, visible_folders
from fnbl_backend.structure_cache import StructureCache
from fnbl_backend.suggest import load_targets


@pytest.fixture
def target(tmp_path):
    for folder in ("b/c", "a", "B2/ü"):
        (tmp_path / "t" / folder).mkdir(parents=True)
    return Target("T", tmp_path / "t")


def labels(root):
    return [folder.label for folder in visible_folders([root], 100)]


def test_survives_a_restart_without_reading_the_target(target, tmp_path, monkeypatch):
    StructureCache(tmp_path / "s").refresh(target)
    expected = labels(scan_target(target))

    def fail(*args):
        raise AssertionError("The target was read again")

    monkeypatch.setattr(structure_cache, "scan_target", fail)
    cache = StructureCache(tmp_path / "s")
    assert labels(load_targets(cache, [target])[0]) == expected
    renamed = cache.tree(replace(target, name="N"))
    assert labels(renamed) == ["N" + label[1:] for label in expected]


def test_unknown_target_is_read_on_first_use(target, tmp_path):
    cache = StructureCache(tmp_path / "s")
    assert labels(load_targets(cache, [target])[0]) == labels(scan_target(target))
    assert cache.get(target.path)


def test_cancelled_refresh_keeps_the_old_structure(target, tmp_path):
    cache = StructureCache(tmp_path / "s")
    old = cache.refresh(target)
    assert cache.refresh(target, cancelled=lambda: True) is None
    assert cache.get(target.path) == old


def test_damaged_file_is_ignored(target, tmp_path):
    cache = StructureCache(tmp_path / "s")
    cache.refresh(target)
    cache._file(target.path).write_text('{"folders": 5}')
    assert StructureCache(tmp_path / "s").get(target.path) is None


def test_forget(target, tmp_path):
    cache = StructureCache(tmp_path / "s")
    cache.refresh(target)
    cache.forget(target.path)
    assert cache.get(target.path) is None and not list((tmp_path / "s").iterdir())


def test_levels_limit_what_the_llm_gets_without_reading_again(tmp_path, monkeypatch):
    (tmp_path / "t/1/2/3/4/5/6/7").mkdir(parents=True)
    target = Target("T", tmp_path / "t")
    cache = StructureCache(tmp_path / "s")
    cache.refresh(target)
    monkeypatch.setattr(structure_cache, "scan_target", None)
    assert labels(cache.tree(target))[-1] == "T/1/2/3/4/5"
    assert labels(cache.tree(replace(target, levels=1))) == ["T", "T/1"]
    assert labels(cache.tree(replace(target, levels=0)))[-1] == "T/1/2/3/4/5/6/7"
    # the whole structure is remembered, also after a restart
    assert len(StructureCache(tmp_path / "s").get(target.path).folders) == 7


def test_blacklisted_folders_are_not_offered(tmp_path):
    for folder in ("a/Node_Modules/x", "a/b", "Logs", "Catalogs"):
        (tmp_path / "t" / folder).mkdir(parents=True)
    cache = StructureCache(tmp_path / "s")
    target = Target("T", tmp_path / "t", blacklist=DEFAULT_BLACKLIST)
    assert labels(cache.tree(target)) == ["T", "T/a", "T/a/b", "T/Catalogs"]
    assert "T/a/b" not in labels(cache.tree(replace(target, blacklist="x, B*")))
    assert "T/Logs" in labels(cache.tree(replace(target, blacklist="")))
