import json
import logging
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtGui import QFont, QFontDatabase

from fnbl_backend.llm import MAX_CONTEXT
from fnbl_backend.locator import FOLDER_BUDGET
from fnbl_backend.prompts import (
    BUILT_IN,
    DEFAULT,
    LOCATIONS,
    MODES,
    NAMES,
    cleaned,
    import_from_fnbn,
)
from fnbl_backend.structure import DEFAULT_BLACKLIST, DEFAULT_LEVELS, Target

logger = logging.getLogger(__name__)

# Smallest and largest value. Below 8192 tokens there is hardly any room for folders.
LIMITS = {"folderLimit": (50, 99999), "tokenLimit": (8192, 262144)}


class Settings(QObject):
    settingsChanged = Signal()

    DEFAULTS = {
        "ollamaUrl": "http://localhost:11434",
        "modelName": "qwen3-vl:4b-instruct-q8_0",
        "folderLimit": FOLDER_BUDGET,
        "tokenLimit": MAX_CONTEXT,
        "blacklist": DEFAULT_BLACKLIST,
        "mode": LOCATIONS,
        "namePrompts": [],
        "namePrompt": DEFAULT,
        "locationPrompts": [],
        "locationPrompt": DEFAULT,
        "sourceFolder": "",
        "targets": [],
    }

    def __init__(self, path: Path, parent=None, fnbn_path: Path | None = None):
        super().__init__(parent)
        self._path = Path(path)
        self._values = self.DEFAULTS.copy()
        self._changed: set[str] = set()  # by this window

        data = {}
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            self._values.update({key: data[key] for key in self.DEFAULTS if key in data})
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as error:
            logger.error("Cannot read %s, using the defaults: %s", self._path, error)
            if self._path.is_file():
                # do not overwrite a broken file with the defaults on the next save
                self._path.replace(self._path.with_suffix(".json.broken"))

        for key in LIMITS:
            self._values[key] = self._limited(key, self._values[key])
        if not isinstance(self._values["blacklist"], str):
            self._values["blacklist"] = DEFAULT_BLACKLIST

        names, locations = self._values["namePrompts"], self._values["locationPrompts"]
        if not names and fnbn_path:
            names = import_from_fnbn(fnbn_path)
        if not locations and data.get("prompt"):  # from the time with a single prompt
            locations = [{"name": DEFAULT, "value": data["prompt"]}]
        self._values["namePrompts"] = cleaned(NAMES, names)
        self._values["locationPrompts"] = cleaned(LOCATIONS, locations)

    @Property(str, notify=settingsChanged)
    def ollamaUrl(self) -> str:
        return self._values["ollamaUrl"]

    @Property(str, notify=settingsChanged)
    def modelName(self) -> str:
        return self._values["modelName"]

    def _limited(self, key: str, value) -> int:
        smallest, largest = LIMITS[key]
        try:
            return max(smallest, min(largest, int(value)))
        except (TypeError, ValueError, OverflowError):
            return self.DEFAULTS[key]

    @Property(int, notify=settingsChanged)
    def folderLimit(self) -> int:
        """Folders per request."""
        return self._values["folderLimit"]

    @Property(int, notify=settingsChanged)
    def tokenLimit(self) -> int:
        """The largest context Ollama is asked for."""
        return self._values["tokenLimit"]

    @Property(str, notify=settingsChanged)
    def blacklist(self) -> str:
        """Comma separated names of folders which are not offered to the LLM."""
        return self._values["blacklist"]

    @Property(str, notify=settingsChanged)
    def mode(self) -> str:
        return self._values["mode"]

    @Property("QVariantList", notify=settingsChanged)
    def namePrompts(self):
        return self._values["namePrompts"]

    @Property("QVariantList", notify=settingsChanged)
    def locationPrompts(self):
        return self._values["locationPrompts"]

    @Property(str, notify=settingsChanged)
    def namePrompt(self) -> str:
        return self._values["namePrompt"]

    @Property(str, notify=settingsChanged)
    def locationPrompt(self) -> str:
        return self._values["locationPrompt"]

    @Slot(str, result=str)
    def builtInPrompt(self, mode: str) -> str:
        return BUILT_IN[mode]

    def prompt_text(self, mode: str) -> str:
        """The text of the active template of a mode."""
        kind = "namePrompt" if mode == NAMES else "locationPrompt"
        templates = {t["name"]: t["value"] for t in self._values[kind + "s"]}
        return templates.get(self._values[kind], templates[DEFAULT])

    @Slot(str)
    def setMode(self, mode: str):
        if mode in MODES and mode != self._values["mode"]:
            self._store(mode=mode)

    @Slot(str, str)
    def activatePrompt(self, mode: str, name: str):
        kind = "namePrompt" if mode == NAMES else "locationPrompt"
        if name != self._values[kind] and any(t["name"] == name for t in self._values[kind + "s"]):
            self._store(**{kind: name})

    @Property(QFont, constant=True)
    def fixedFont(self):
        return QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)

    @Slot(str, str, "QVariantList", "QVariantList")
    def save(self, ollamaUrl: str, modelName: str, namePrompts, locationPrompts):
        names, locations = cleaned(NAMES, namePrompts), cleaned(LOCATIONS, locationPrompts)

        def active(kind: str, templates) -> str:
            name = self._values[kind]
            return name if any(t["name"] == name for t in templates) else DEFAULT

        self._store(
            ollamaUrl=ollamaUrl.strip() or self.DEFAULTS["ollamaUrl"],
            modelName=modelName.strip() or self.DEFAULTS["modelName"],
            namePrompts=names,
            locationPrompts=locations,
            namePrompt=active("namePrompt", names),
            locationPrompt=active("locationPrompt", locations),
        )

    @Slot(int, int)
    def saveLimits(self, folderLimit: int, tokenLimit: int):
        self._store(
            folderLimit=self._limited("folderLimit", folderLimit),
            tokenLimit=self._limited("tokenLimit", tokenLimit),
        )

    @Slot(str)
    def saveBlacklist(self, blacklist: str):
        """An empty one is valid, it offers all folders."""
        names = (name.strip() for name in blacklist.replace("\n", ",").split(","))
        self._store(blacklist=", ".join(name for name in names if name))

    @property
    def source_folder(self) -> str:
        return self._values["sourceFolder"]

    @source_folder.setter
    def source_folder(self, value: str):
        self._store(sourceFolder=value)

    @property
    def targets(self) -> list[Target]:
        return [
            Target(
                entry["name"],
                Path(entry["path"]),
                entry.get("description", ""),
                int(entry.get("levels", DEFAULT_LEVELS)),
                self.blacklist,
            )
            for entry in self._values["targets"]
        ]

    @targets.setter
    def targets(self, targets: list[Target]):
        self._store(
            targets=[
                {
                    "name": t.name,
                    "path": str(t.path),
                    "description": t.description,
                    "levels": t.levels,
                }
                for t in targets
            ]
        )

    def _merged(self) -> dict:
        """Several windows may be open: keep what another one saved, unless changed here."""
        try:
            saved = json.loads(self._path.read_text(encoding="utf-8"))
            others = {k: saved[k] for k in self.DEFAULTS if k in saved and k not in self._changed}
        except (OSError, ValueError, TypeError):
            return self._values
        return self._values | others

    def _store(self, **changes):
        self._values = self._values | changes
        self._changed |= changes.keys()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self._path.with_suffix(".json.tmp")
        temporary_path.write_text(
            json.dumps(self._merged(), indent=4, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        temporary_path.replace(self._path)
        self.settingsChanged.emit()
