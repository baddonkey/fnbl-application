"""Every library has to be documented, and has to fit the MIT License of FNBL."""

import re
from pathlib import Path

from tools.collect_licenses import libraries

LEGAL = Path(__file__).resolve().parent.parent / "FnblApp" / "legal"


def test_all_libraries_are_documented():
    overview = (LEGAL / "ThirdParty.md").read_text("utf-8")
    texts = (LEGAL / "Libraries.txt").read_text("utf-8")
    for name in libraries():
        assert re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", overview), f"{name} is missing in ThirdParty.md"
        assert re.search(rf"^{re.escape(name)}(:|$)", texts, re.MULTILINE), f"run tools/collect_licenses.py for {name}"


def test_no_library_requires_the_gpl():
    for name, library in libraries().items():
        data = library.metadata
        text = " ".join([data.get("License-Expression") or "", (data.get("License") or "")[:200], *data.get_all("Classifier", [])])
        if re.search(r"GPL|GNU|Affero", text):
            assert "LGPL" in text, f"{name}: {text}"
