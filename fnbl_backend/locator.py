"""Asks the LLM for the best folder, feeding it the structure of the targets."""

import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import ollama

from fnbl_backend.content import Content
from fnbl_backend.llm import Cancelled, Llm
from fnbl_backend.structure import Folder, Target, visible_folders, without_folder

logger = logging.getLogger(__name__)

NO_MATCH = "NO_MATCH"

# Folders per request. Larger structures are walked top-down in several requests.
FOLDER_BUDGET = 250


@dataclass(frozen=True)
class Suggestion:
    folder: Folder | None
    reason: str


class Locator:
    def __init__(
        self,
        client: ollama.Client,
        model: str,
        prompt: str,
        targets: list[Target],
        roots: list[Folder],
        cancelled: Callable[[], bool] = lambda: False,
        budget: int = FOLDER_BUDGET,
    ):
        self._llm = Llm(client, model)
        self._prompt = prompt
        self._targets = targets
        self._roots = roots
        self._cancelled = cancelled
        self._budget = budget

    def suggest(self, file: Path, content: Content, hint: str = "") -> Suggestion:
        best = Suggestion(None, "")
        start = self._roots
        if file.is_dir():
            start = without_folder(self._roots, file)
            if len(start) < len(self._roots):
                raise ValueError("The folder contains a target and cannot be moved")

        while True:
            shown = visible_folders(start, self._budget)
            answer = self._pick(file, content, shown, hint)

            if answer.folder is None:
                # keep the folder found one level up, if any
                return best if best.folder else answer

            children = answer.folder.children
            if not children or children[0] in shown:
                return answer

            # The subfolders did not fit into the request: look into them now.
            best = answer
            start = [answer.folder]

    def _pick(
        self, file: Path, content: Content, folders: list[Folder], hint: str
    ) -> Suggestion:
        """Pick one folder; a list exceeding the budget is played as a tournament."""
        while len(folders) > self._budget:
            answers = [
                self._ask(file, content, folders[i : i + self._budget], hint)
                for i in range(0, len(folders), self._budget)
            ]
            matches = [answer for answer in answers if answer.folder]
            if not matches:
                return answers[0]
            if len(matches) == 1:
                return matches[0]
            folders = [match.folder for match in matches]

        return self._ask(file, content, folders, hint)

    def _ask(
        self, file: Path, content: Content, folders: list[Folder], hint: str
    ) -> Suggestion:
        if self._cancelled():
            raise Cancelled

        by_label = {folder.label: folder for folder in folders}
        prompt = build_prompt(self._prompt, file, content, self._targets, folders, hint)

        logger.info("%s: choosing from %d folders", file.name, len(folders))
        answer = self._llm.ask(
            prompt,
            content.image,
            {
                "reason": {"type": "string"},
                # The enum restricts the answer to folders which really exist.
                "folder": {"type": "string", "enum": [*by_label, NO_MATCH]},
            },
        )
        label, reason = answer["folder"], answer["reason"]

        if label == NO_MATCH:
            return Suggestion(None, reason)
        if label not in by_label:
            raise ValueError(f"The model suggested an unknown folder: {label}")
        return Suggestion(by_label[label], reason)


def build_prompt(
    template: str,
    file: Path,
    content: Content,
    targets: list[Target],
    folders: list[Folder],
    hint: str = "",
) -> str:
    lines = []
    for target in targets:
        own = [
            folder.label
            for folder in folders
            if folder.label == target.name or folder.label.startswith(target.name + "/")
        ]
        if own:
            title = f'Record management system "{target.name}"'
            if target.description:
                title += f": {target.description}"
            lines += [title, *(f"- {label}" for label in own), ""]

    values = {
        "structure": "\n".join(lines).strip(),
        "filename": file.name,
        "text": content.text or "(no text available)",
    }
    # An edited prompt must never lose the structure or the file.
    for name in values:
        if f"{{{name}}}" not in template:
            template += f"\n\n{{{name}}}"

    hint = " ".join(hint.split())
    if hint and "{hint}" not in template:
        # at the end, clearly separated from the text of the document
        template += (
            "\n\nHint of the user where this document belongs. It is more important than your "
            "own judgment, follow it as far as a matching folder exists: {hint}"
        )
    values["hint"] = hint

    # A single pass, so placeholders inside of the document text are left alone.
    return re.sub(r"\{(structure|filename|text|hint)\}", lambda m: values[m[1]], template)
