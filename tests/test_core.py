import json
import os
import stat
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtGui import QColor, QImage

from fnbl_backend import mover
from fnbl_backend.content import Content, extract_content
from fnbl_backend.locator import NO_MATCH, Cancelled, Locator, build_prompt
from fnbl_backend.mover import move_file, undo_move
from fnbl_backend.prompts import DEFAULT_LOCATION_PROMPT as DEFAULT_PROMPT
from fnbl_backend.structure import Target, matching_folders, scan_target, visible_folders
from tests.pdf import write_pdf


class FakeClient:
    """Answers with the first wanted label which is offered in the request."""

    def __init__(self, *wanted):
        self.wanted = wanted
        self.requests = []

    def chat(self, **request):
        self.requests.append(request)
        offered = request["format"]["properties"]["folder"]["enum"]
        folder = next((label for label in self.wanted if label in offered), NO_MATCH)
        content = json.dumps({"reason": "because", "folder": folder})
        return SimpleNamespace(message=SimpleNamespace(content=content))


def sent(request) -> str:
    return "".join(message["content"] for message in request["messages"])


def make_target(root: Path, name: str, *folders: str, description="") -> Target:
    for folder in folders:
        (root / name / folder).mkdir(parents=True)
    return Target(name, root / name, description)


def suggest(client, targets, budget=250, prompt=DEFAULT_PROMPT, cancelled=lambda: False):
    roots = [scan_target(target) for target in targets]
    locator = Locator(client, "model", prompt, targets, roots, cancelled, budget)
    return locator.suggest(Path("doc.pdf"), Content(text="hello"))


def test_scan_skips_hidden_folders_and_files(tmp_path):
    target = make_target(tmp_path, "A", "b/c", ".git/x", "a")
    (target.path / "file.txt").touch()
    labels = [f.label for f in visible_folders([scan_target(target)], 100)]
    assert labels == ["A", "A/a", "A/b", "A/b/c"]


def test_scan_of_missing_target_fails(tmp_path):
    with pytest.raises(OSError):
        scan_target(Target("A", tmp_path / "missing"))


def test_llm_gets_structure_of_all_targets(tmp_path):
    targets = [
        make_target(tmp_path, "Private", "Tax/2024", description="my own papers"),
        make_target(tmp_path, "Company", "Invoices"),
    ]
    client = FakeClient("Private/Tax/2024")
    suggestion = suggest(client, targets)

    assert suggestion.folder.path == tmp_path / "Private" / "Tax" / "2024"
    assert len(client.requests) == 1
    prompt = sent(client.requests[0])
    for expected in ("my own papers", "- Private/Tax/2024", "- Company/Invoices", "doc.pdf", "hello"):
        assert expected in prompt


def test_prompt_and_answer_are_logged(tmp_path, caplog):
    caplog.set_level("INFO", logger="fnbl_backend.llm")
    client = FakeClient("A/b")
    suggest(client, [make_target(tmp_path, "A", "b")])
    prompt = sent(client.requests[0])
    assert f"Prompt: {prompt}" in caplog.messages
    assert any(message.startswith("Answer: ") for message in caplog.messages)


def offered(client, number=0):
    return client.requests[number]["format"]["properties"]["folder"]["enum"]


@pytest.mark.parametrize("hint", ["Hacks", "hack", "Security/Hacks"])
def test_folder_matching_the_hint_is_offered_first(tmp_path, hint):
    folders = [f"d{i:02}/s{j}" for i in range(12) for j in range(8)]
    more = [f"Security/x{j}" for j in range(8)]
    target = make_target(tmp_path, "A", *folders, "Security/Hacks", "Security/Other", *more)
    client = FakeClient("A/Security/Hacks")
    locator = Locator(client, "m", DEFAULT_PROMPT, [target], [scan_target(target)], budget=20)
    suggestion = locator.suggest(Path("doc.pdf"), Content(text="hello"), hint)
    assert suggestion.folder.label == "A/Security/Hacks" and len(client.requests) == 1
    assert "A/Security/Other" not in offered(client)
    assert "- A/Security (more subfolders)" in sent(client.requests[0])


def test_better_matches_of_the_hint_come_first(tmp_path):
    target = make_target(tmp_path, "A", "Clients", "Clients/Acme", "Old/Acme", "Client list")
    found = matching_folders([scan_target(target)], "client Acme")
    assert found[0][-1].label == "A/Clients/Acme"
    assert matching_folders([scan_target(target)], "") == []


def test_common_word_in_the_hint_does_not_push_out_the_rest(tmp_path):
    folders = [f"d{i}/client {j}" for i in range(8) for j in range(8)]
    roots = [scan_target(make_target(tmp_path, "A", *folders))]
    shown = [folder.label for folder in visible_folders(roots, 20, "client")]
    assert len(shown) <= 20 and all(f"A/d{i}" in shown for i in range(8))


def test_partly_shown_folder_is_looked_into(tmp_path):
    folders = [f"d{i:02}/s{j}" for i in range(12) for j in range(8)]
    more = [f"Security/x{j}" for j in range(8)]
    target = make_target(tmp_path, "A", *folders, "Security/Hacks", "Security/Other", *more)
    client = FakeClient("A/Security/Other", "A/Security")
    locator = Locator(client, "m", DEFAULT_PROMPT, [target], [scan_target(target)], budget=20)
    suggestion = locator.suggest(Path("doc.pdf"), Content(text="hello"), "Hacks")
    assert suggestion.folder.label == "A/Security/Other" and len(client.requests) == 2


def test_grouped_structure_contains_every_folder(tmp_path):
    target = make_target(tmp_path, "A", "b/c", "b/d", "e")
    client = FakeClient("A/b/d")
    locator = Locator(client, "m", DEFAULT_PROMPT, [target], [scan_target(target)], grouped=True)
    assert locator.suggest(Path("doc.pdf"), Content(text="x")).folder.label == "A/b/d"
    prompt = sent(client.requests[0])
    assert "- A\n- A/: b | e\n- A/b/: c | d\n" in prompt
    assert offered(client) == ["A", "A/b", "A/b/c", "A/b/d", "A/e", NO_MATCH]


def test_start_of_the_prompt_is_the_same_for_all_files(tmp_path):
    target = make_target(tmp_path, "A", "b", "c")
    client = FakeClient("A/b")
    locator = Locator(client, "m", DEFAULT_PROMPT, [target], [scan_target(target)])
    locator.suggest(Path("x.pdf"), Content(text="one", image=b"1"), "first")
    locator.suggest(Path("y.pdf"), Content(text="two" * 900))
    first, second = client.requests
    assert first["messages"][0] == second["messages"][0]
    assert "- A/c" in first["messages"][0]["content"] and "images" not in first["messages"][0]
    assert "x.pdf" in first["messages"][1]["content"] and first["messages"][1]["images"] == [b"1"]
    assert first["options"]["num_ctx"] == second["options"]["num_ctx"]


def test_complete_structure_has_no_marks(tmp_path):
    client = FakeClient("A/b")
    suggest(client, [make_target(tmp_path, "A", "b/c")])
    assert "more subfolders" not in sent(client.requests[0])


def test_fewer_folders_are_offered_if_the_tokens_do_not_suffice(tmp_path):
    folders = [f"{i:03} {'x' * 40}" for i in range(400)]
    target = make_target(tmp_path, "A", *folders)
    client = FakeClient(f"A/{folders[399]}")
    locator = Locator(
        client, "m", DEFAULT_PROMPT, [target], [scan_target(target)], budget=600, max_context=8192
    )
    suggestion = locator.suggest(Path("doc.pdf"), Content(text="x" * 3000))
    assert suggestion.folder.label == f"A/{folders[399]}" and len(client.requests) > 1
    for request in client.requests:
        assert request["options"]["num_ctx"] == 8192
        assert len(sent(request)) / 2.5 + 512 + 2048 <= 8192


def test_no_match(tmp_path):
    suggestion = suggest(FakeClient(), [make_target(tmp_path, "A", "b")])
    assert suggestion.folder is None


def test_large_structure_is_walked_down(tmp_path):
    folders = [f"d{i}/s{j}" for i in range(8) for j in range(8)]
    client = FakeClient("A/d3/s5", "A/d3")
    suggestion = suggest(client, [make_target(tmp_path, "A", *folders)], budget=10)
    assert suggestion.folder.label == "A/d3/s5"
    assert len(client.requests) == 2
    # a changing context size would make Ollama reload the model
    assert len({request["options"]["num_ctx"] for request in client.requests}) == 1


def test_walk_down_keeps_parent_if_no_subfolder_matches(tmp_path):
    folders = [f"d{i}/s{j}" for i in range(8) for j in range(8)]

    class Once(FakeClient):
        def chat(self, **request):
            answer = super().chat(**request)
            self.wanted = ()
            return answer

    suggestion = suggest(Once("A/d3"), [make_target(tmp_path, "A", *folders)], budget=10)
    assert suggestion.folder.label == "A/d3"


@pytest.mark.parametrize("wanted", ["A/f00", "A/f17", "A/f39"])
def test_flat_folder_exceeding_budget_offers_every_folder(tmp_path, wanted):
    client = FakeClient(wanted)
    target = make_target(tmp_path, "A", *(f"f{i:02}" for i in range(40)))
    assert suggest(client, [target], budget=10).folder.label == wanted
    for request in client.requests:
        assert len(request["format"]["properties"]["folder"]["enum"]) <= 11


def test_flat_folder_tournament_with_several_winners(tmp_path):
    client = FakeClient("A/f35", "A/f05", "A/f15")
    target = make_target(tmp_path, "A", *(f"f{i:02}" for i in range(40)))
    assert suggest(client, [target], budget=10).folder.label == "A/f35"


def test_cancel(tmp_path):
    with pytest.raises(Cancelled):
        suggest(FakeClient(), [make_target(tmp_path, "A", "b")], cancelled=lambda: True)


def test_prompt_without_placeholders_still_gets_everything(tmp_path):
    target = make_target(tmp_path, "A", "b")
    folders = visible_folders([scan_target(target)], 10)
    prompt = build_prompt("Hi { }", Path("x.pdf"), Content(text="{structure}"), [target], folders)
    assert "- A/b" in prompt and "x.pdf" in prompt
    assert prompt.endswith("{structure}")  # document text is not expanded


def test_move_never_overwrites_and_can_be_undone(tmp_path):
    source, folder = tmp_path / "a.txt", tmp_path / "t"
    folder.mkdir()
    source.write_text("new")
    (folder / "a.txt").write_text("old")

    moved = move_file(source, folder)
    assert moved.name == "a (1).txt" and moved.read_text() == "new"
    assert (folder / "a.txt").read_text() == "old"

    undo_move(source, moved)
    assert source.read_text() == "new" and not moved.exists()


def test_undo_does_not_overwrite(tmp_path):
    original, current = tmp_path / "a.txt", tmp_path / "b.txt"
    original.touch()
    current.touch()
    with pytest.raises(FileExistsError):
        undo_move(original, current)


def test_pdf_content(tmp_path):
    path = tmp_path / "x.pdf"
    write_pdf(path, "Invoice 42")
    content = extract_content(path)
    assert content.text == "Invoice 42"
    image = QImage.fromData(content.image)
    assert (image.width(), image.height()) == (848, 1200)
    assert image.pixelColor(5, 5) == QColor("white")
    dark = [x for x in range(848) for y in range(160, 210) if image.pixelColor(x, y).lightness() < 50]
    assert 90 < min(dark) < max(dark) < 400  # the text is where it belongs
    path.unlink()  # not kept open


def test_password_protected_pdf():
    with pytest.raises(ValueError, match="password"):
        extract_content(Path(__file__).parent / "files" / "locked.pdf")


@pytest.mark.parametrize("suffix", [".png", ".jpg"])
def test_images_are_scaled_down_but_never_up(tmp_path, suffix):
    for size, expected in ((2400, 1200), (600, 600)):
        path = tmp_path / f"{size}{suffix}"
        image = QImage(size, size // 2, QImage.Format.Format_ARGB32)
        image.fill(QColor("red") if suffix == ".jpg" else QColor(0, 0, 0, 0))
        assert image.save(str(path))
        result = QImage.fromData(extract_content(path).image)
        assert (result.width(), result.height()) == (expected, expected // 2)
        color = result.pixelColor(50, 50)
        if suffix == ".jpg":
            assert color.red() > 240 and color.blue() < 15
        else:
            assert color == QColor("white")  # transparent
        path.unlink()


def test_damaged_image(tmp_path):
    path = tmp_path / "x.png"
    path.write_bytes(b"nope")
    with pytest.raises(ValueError, match="damaged"):
        extract_content(path)


def test_damaged_pdf_has_a_readable_error(tmp_path):
    path = tmp_path / "x.pdf"
    path.write_bytes(b"nope")
    with pytest.raises(ValueError, match="damaged"):
        extract_content(path)


@pytest.fixture
def move_env(tmp_path):
    source, folder = tmp_path / "a.txt", tmp_path / "t"
    folder.mkdir()
    source.write_text("content")
    return source, folder


def test_damaged_copy_keeps_the_source(move_env, monkeypatch):
    source, folder = move_env
    copy2 = mover.shutil.copy2

    def damaging_copy(a, b):
        copy2(a, b)
        Path(b).write_text("c0ntent")

    monkeypatch.setattr(mover.shutil, "copy2", damaging_copy)
    with pytest.raises(mover.VerificationError):
        move_file(source, folder)
    assert source.read_text() == "content"
    assert not list(folder.iterdir())


def test_source_changed_while_moving_is_kept(move_env, monkeypatch):
    source, folder = move_env
    reserve = mover._reserve

    def changing(*args):
        source.write_text("newer content")
        return reserve(*args)

    monkeypatch.setattr(mover, "_reserve", changing)
    with pytest.raises(mover.VerificationError):
        move_file(source, folder)
    assert source.read_text() == "newer content"
    assert not list(folder.iterdir())


def test_source_is_verified_before_it_is_removed(move_env, monkeypatch):
    source, folder = move_env
    steps = []
    digest, remove = mover.sha256, mover._remove
    monkeypatch.setattr(mover, "sha256", lambda p: steps.append("hash") or digest(p))
    monkeypatch.setattr(mover, "_remove", lambda p: steps.append("remove") or remove(p))
    move_file(source, folder)
    assert steps == ["hash", "hash", "remove"]


@pytest.mark.skipif(os.name != "nt", reason="open files are only locked on Windows")
def test_file_in_use_is_not_duplicated(move_env):
    source, folder = move_env
    with source.open("rb"):
        with pytest.raises(OSError):
            move_file(source, folder)
    assert source.read_text() == "content"
    assert not list(folder.iterdir())


def test_failed_move_removes_the_created_folder(move_env, monkeypatch):
    source, folder = move_env
    monkeypatch.setattr(mover, "sha256", lambda path: str(path))
    with pytest.raises(mover.VerificationError):
        move_file(source, folder, "kept")
    assert source.exists() and not (folder / "kept").exists()


def test_move_keeps_dates_and_read_only(move_env):
    source, folder = move_env
    os.utime(source, (1_000_000_000, 1_000_000_000))
    source.chmod(stat.S_IREAD)
    before = source.stat()
    moved = move_file(source, folder)
    after = moved.stat()
    assert not source.exists()
    assert after.st_mtime == before.st_mtime
    assert not after.st_mode & stat.S_IWRITE
    if os.name == "nt":
        assert after.st_birthtime_ns == before.st_birthtime_ns
    moved.chmod(stat.S_IREAD | stat.S_IWRITE)


def test_hint_is_part_of_every_request(tmp_path):
    folders = [f"d{i}/s{j}" for i in range(8) for j in range(8)]
    target = make_target(tmp_path, "A", *folders)
    client = FakeClient("A/d3/s5", "A/d3")
    locator = Locator(client, "m", DEFAULT_PROMPT, [target], [scan_target(target)], budget=10)
    locator.suggest(Path("doc.pdf"), Content(text="hello {hint}"), "goes to d3")
    prompts = [sent(request) for request in client.requests]
    assert len(prompts) == 2 and all(p.endswith("goes to d3") for p in prompts)
    assert all("hello {hint}" in p for p in prompts)


def test_without_hint_the_prompt_does_not_mention_one(tmp_path):
    client = FakeClient("A/b")
    suggest(client, [make_target(tmp_path, "A", "b")])
    assert "Hint" not in sent(client.requests[0])
