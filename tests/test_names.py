import json
import os
from types import SimpleNamespace

import pytest

from fnbl_backend.content import Content, _date, extract_content
from fnbl_backend.mover import rename_file, undo_rename
from fnbl_backend.namer import MAX_LENGTH, Namer, build_name_prompt, clean_filename
from fnbl_backend.prompts import DEFAULT, DEFAULT_NAME_PROMPT, LOCATIONS, NAMES
from fnbl_backend.settings import Settings
from tests.pdf import write_pdf


@pytest.fixture
def file(tmp_path):
    path = tmp_path / "scan.PDF"
    path.write_text("x")
    return path


@pytest.mark.parametrize(
    "name, expected",
    [
        ("20240101_Title.pdf", "20240101_Title.PDF"),
        ("20240101_Title", "20240101_Title.PDF"),
        ("Title v1.2", "Title v1.2.PDF"),
        ("a/b\\c: d?.pdf", "a-b-c- d.PDF"),
        ("../../evil.pdf", "-..-evil.PDF"),
        ("CON.pdf", "_CON.PDF"),
        (" .hidden. ", "hidden.PDF"),
        ("Title.docx", "Title.docx.PDF"),
    ],
)
def test_clean_filename(file, name, expected):
    assert clean_filename(name, file) == expected


def test_clean_filename_limits(file):
    assert len(clean_filename("x" * 300, file)) == MAX_LENGTH
    assert clean_filename("a.jpeg", file.with_suffix(".jpg")) == "a.jpg"
    for empty in ("", "???", ".pdf"):
        with pytest.raises(ValueError):
            clean_filename(empty, file)


def test_namer_never_sees_folders(file):
    requests = []

    def chat(**request):
        requests.append(request)
        return SimpleNamespace(message=SimpleNamespace(content=json.dumps({"filename": "New"})))

    namer = Namer(SimpleNamespace(chat=chat), "m", DEFAULT_NAME_PROMPT)
    content = Content(text="body {suffix}", created="20200102")
    assert namer.suggest(file, content, "use the number") == "New.PDF"
    prompt = requests[0]["messages"][0]["content"]
    assert "20200102" in prompt and "use the number" in prompt and "body {suffix}" in prompt
    assert "{structure}" not in prompt and "Record management" not in prompt


def test_fnbn_prompt_without_text_still_gets_the_text(file):
    assert "invoice 5" in build_name_prompt("Name it", file, Content(text="invoice 5"))
    assert "scan.PDF" in build_name_prompt("Name it", file, Content())
    # with an image the old, bad name would only distract
    assert "scan.PDF" not in build_name_prompt("Name it", file, Content(image=b"x"))


def test_rename_never_overwrites_and_can_be_undone(file):
    (file.parent / "new.PDF").write_text("other")
    renamed = rename_file(file, "new.PDF")
    assert renamed.name == "new (1).PDF"
    undo_rename(file, renamed)
    assert file.read_text() == "x" and (file.parent / "new.PDF").read_text() == "other"


def test_rename_changes_only_the_case(file):
    assert rename_file(file, "SCAN.PDF").name == "SCAN.PDF"
    assert os.listdir(file.parent) == ["SCAN.PDF"]


def test_undo_rename_does_not_overwrite(file):
    renamed = rename_file(file, "new.PDF")
    file.write_text("somebody else")
    with pytest.raises(FileExistsError):
        undo_rename(file, renamed)


def test_dates(tmp_path):
    assert _date("D:20240131120000+01'00'") == "20240131"
    assert _date("2024-01-31T12:00:00Z") == "20240131"
    assert _date("nonsense 12") == ""
    path = tmp_path / "x.pdf"
    write_pdf(path, created="D:20190203000000")
    assert extract_content(path).created == "20190203"


def test_single_prompt_of_older_versions_becomes_the_location_default(tmp_path, qt_app):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"prompt": "my own", "modelName": "m"}))
    settings = Settings(path)
    assert settings.prompt_text(LOCATIONS) == "my own"
    assert settings.prompt_text(NAMES) == DEFAULT_NAME_PROMPT
    assert settings.modelName == "m"


def test_prompts_of_fnbn_are_taken_over_once(tmp_path, qt_app):
    fnbn, path = tmp_path / "fnbn.json", tmp_path / "settings.json"
    prompts = [{"name": "Default", "value": "D"}, {"name": "Alternate", "value": "A"}]
    fnbn.write_text(json.dumps({"prompts": prompts}))
    before = fnbn.read_bytes()
    settings = Settings(path, fnbn_path=fnbn)
    assert settings.namePrompts == prompts
    settings.save("u", "m", prompts[:1], [])
    assert Settings(path, fnbn_path=fnbn).namePrompts == prompts[:1]
    assert fnbn.read_bytes() == before


def test_limits_are_saved_and_kept_within_their_range(tmp_path, qt_app):
    path = tmp_path / "settings.json"
    settings = Settings(path)
    assert (settings.folderLimit, settings.tokenLimit) == (600, 65536)
    settings.saveLimits(3000, 131072)
    assert (Settings(path).folderLimit, Settings(path).tokenLimit) == (3000, 131072)
    settings.saveLimits(1, 10**9)
    assert (settings.folderLimit, settings.tokenLimit) == (50, 262144)
    path.write_text(json.dumps({"folderLimit": "many", "tokenLimit": None}))
    settings = Settings(path)
    assert (settings.folderLimit, settings.tokenLimit) == (600, 65536)


def test_templates_are_separate_and_default_cannot_be_lost(tmp_path, qt_app):
    settings = Settings(tmp_path / "settings.json")
    settings.save("u", "m", [{"name": "Invoices", "value": "I"}], [])
    settings.activatePrompt(NAMES, "Invoices")
    settings.activatePrompt(LOCATIONS, "Invoices")  # does not exist there
    settings = Settings(tmp_path / "settings.json")
    assert settings.prompt_text(NAMES) == "I" and settings.locationPrompt == DEFAULT
    settings.save("u", "m", [], [])
    assert settings.namePrompt == DEFAULT and settings.prompt_text(NAMES) == DEFAULT_NAME_PROMPT
