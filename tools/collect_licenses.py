"""Writes the license texts of all Python libraries FNBL needs to FnblApp/legal/Libraries.txt.

Run it after changing a dependency, in an environment with exactly the versions to be documented.
"""

import re
import sys
import tomllib
from importlib import metadata
from pathlib import Path

from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "FnblApp" / "legal" / "Libraries.txt"


def normalized(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def libraries() -> dict[str, metadata.Distribution]:
    """The dependencies in pyproject.toml, and everything they need themselves."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
    found = {}
    pending = list(project["dependencies"])
    while pending:
        requirement = Requirement(pending.pop())
        name = normalized(requirement.name)
        if name in found or requirement.marker and not requirement.marker.evaluate({"extra": ""}):
            continue
        found[name] = metadata.distribution(name)
        pending += found[name].requires or []
    return dict(sorted(found.items()))


def license_files(library: metadata.Distribution) -> list[tuple[str, str]]:
    files = [
        file for file in library.files or []
        if ".dist-info" in file.parts[0]
        and re.search(r"licen|copying|notice|authors", "/".join(file.parts[1:]), re.IGNORECASE)
    ]
    return [
        ("/".join(file.parts[1:]), file.locate().read_text("utf-8", "replace").strip())
        for file in sorted(files, key=str)
        # Qt is used under the LGPL, whose text is in a file of its own
        if "Qt-Commercial" not in str(file)
    ]


def main():
    line = "=" * 80
    parts = ["License texts of the Python libraries used by FNBL.\nCreated by tools/collect_licenses.py."]
    for name, library in libraries().items():
        texts = license_files(library)
        if not texts:
            parts.append(f"{line}\n{name}\n{line}\n\nSee ThirdParty.md and LGPL-3.0.txt.")
        for file, text in texts:
            parts.append(f"{line}\n{name}: {file}\n{line}\n\n{text}")
    python = Path(sys.base_prefix) / "LICENSE.txt"
    parts.append(f"{line}\nPython\n{line}\n\n{python.read_text('utf-8', 'replace').strip()}")
    TARGET.write_text("\n\n".join(parts) + "\n", "utf-8", newline="\n")
    print(f"{TARGET}: {', '.join(libraries())}")


if __name__ == "__main__":
    main()
