import logging
from pathlib import Path

import httpx
import ollama
from PySide6.QtCore import QThread, Signal

from fnbl_backend.content import extract_content
from fnbl_backend.llm import Cancelled, create_client
from fnbl_backend.locator import Locator
from fnbl_backend.namer import Namer
from fnbl_backend.structure import Folder, Target, count_folders
from fnbl_backend.structure_cache import StructureCache

logger = logging.getLogger(__name__)


def load_targets(
    cache: StructureCache, targets: list[Target], cancelled=lambda: False, progress=lambda count: None
) -> list[Folder]:
    """The structures of all targets, read from the disk only if not known yet.

    Fails if one is missing: suggesting from the rest only would silently misfile."""
    roots = []
    for target in targets:
        try:
            root = cache.tree(target, cancelled, progress)
        except OSError as error:
            raise RuntimeError(f'Target "{target.name}" is not available: {target.path}') from error
        logger.info("Target %s: %d folders", target.name, count_folders(root))
        roots.append(root)
    return roots


class SuggestWorker(QThread):
    """Works on plain data only; the models are updated by the GUI thread."""

    statusChanged = Signal(str)
    progressChanged = Signal(int)
    suggested = Signal(object, object)  # Path, Suggestion or filename
    failed = Signal(object, str)  # Path, message

    def __init__(
        self,
        files: list[tuple[Path, str]],
        url: str,
        model: str,
        prompt: str,
        max_context: int,
        parent=None,
    ):
        super().__init__(parent)
        self.error = ""
        self.cancelled = False
        self._files = files  # with the hint of the user
        self._url = url
        self._model = model
        self._prompt = prompt
        self._max_context = max_context

    def _create(self) -> Locator | Namer:
        raise NotImplementedError

    def run(self):
        try:
            suggester = self._create()
            for number, (file, hint) in enumerate(self._files):
                if self.isInterruptionRequested():
                    raise Cancelled
                self.statusChanged.emit(file.name)
                self._suggest(suggester, file, hint)
                self.progressChanged.emit(int((number + 1) / len(self._files) * 100))
        except Cancelled:
            self.cancelled = True
        except (ConnectionError, httpx.TransportError) as error:
            logger.error("Ollama is not reachable: %s", error)
            self.error = f"Ollama is not reachable at {self._url}"
        except ollama.ResponseError as error:
            logger.error("Ollama error: %s", error)
            self.error = f"Ollama: {error.error}"
        except Exception as error:
            logger.exception("Suggesting failed")
            self.error = str(error)

    def _suggest(self, suggester: Locator | Namer, file: Path, hint: str):
        """Problems of a single file must not stop the others."""
        try:
            suggestion = suggester.suggest(file, extract_content(file), hint)
        except (OSError, ValueError, RuntimeError) as error:
            if isinstance(error, ConnectionError):
                raise
            logger.warning("No suggestion for %s: %s", file, error)
            self.failed.emit(file, str(error))
        else:
            self.suggested.emit(file, suggestion)


class NameWorker(SuggestWorker):
    def _create(self) -> Namer:
        return Namer(
            create_client(self._url),
            self._model,
            self._prompt,
            self.isInterruptionRequested,
            self._max_context,
        )


class LocationWorker(SuggestWorker):
    def __init__(
        self, *args, targets: list[Target], cache: StructureCache, folder_limit: int, parent=None
    ):
        super().__init__(*args, parent=parent)
        self._targets = targets
        self._cache = cache
        self._folder_limit = folder_limit

    def _create(self) -> Locator:
        roots = load_targets(
            self._cache,
            self._targets,
            self.isInterruptionRequested,
            lambda count: self.statusChanged.emit(f"Reading the target folders: {count}"),
        )
        return Locator(
            create_client(self._url),
            self._model,
            self._prompt,
            self._targets,
            roots,
            self.isInterruptionRequested,
            self._folder_limit,
            self._max_context,
        )
