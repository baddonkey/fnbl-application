import re
import sys
from pathlib import Path

import pytest

from fnbl_backend import __version__, app

ROOT = Path(__file__).resolve().parent.parent


def test_version_is_semantic():
    number = r"(0|[1-9]\d*)"
    assert re.fullmatch(rf"{number}\.{number}\.{number}(-[0-9A-Za-z.-]+)?", __version__)


def test_changelog_starts_with_the_current_version():
    changelog = (ROOT / "CHANGELOG.md").read_text("utf-8")
    versions = re.findall(r"^## \[(\d[^\]]*)\] - \d{4}-\d{2}-\d{2}$", changelog, re.MULTILINE)
    assert versions[0] == __version__


def test_version_is_shown(monkeypatch, capsys):
    monkeypatch.setattr(app, "setup_logging", lambda: None)
    monkeypatch.setattr(sys, "argv", ["fnbl-application", "--version"])
    with pytest.raises(SystemExit) as exit_:
        app.main()
    assert exit_.value.code == 0
    assert capsys.readouterr().out.strip() == f"FNBL {__version__}"
    assert app.TITLE.endswith(__version__)
