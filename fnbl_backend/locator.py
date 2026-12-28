"""Asks the LLM for the best folder, feeding it the structure of the targets."""

import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Collection

import ollama

from fnbl_backend.content import Content
from fnbl_backend.llm import MAX_CONTEXT, Cancelled, Llm
from fnbl_backend.structure import Folder, Target, visible_folders, without_folder

logger = logging.getLogger(__name__)

NO_MATCH = "NO_MATCH"

# Folders per request, the default of the setting. Larger structures are walked top-down
# in several requests.
FOLDER_BUDGET = 600

MORE = " (more subfolders)"
MORE_NOTE = (
    f'Folders marked with "{MORE.strip()}" have subfolders which are not listed here. If the '
    "document or the hint of the user could belong to such a subfolder, answer with the marked "
    "folder, without the mark. You can choose from its subfolders afterwards."
)
GROUPED_NOTE = (
    'In this list, each line "- A/B/: C | D" contains the subfolders C and D of the folder '
    "A/B. Answer with the full path of a folder, here A/B/C, A/B/D or A/B."
)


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
        max_context: int = MAX_CONTEXT,
        grouped: bool = False,
    ):
        self.llm = Llm(client, model, max_context)
        self._prompt = prompt
        self._targets = targets
        self._roots = roots
        self._cancelled = cancelled
        self._budget = budget
        self._grouped = grouped  # an experiment to save tokens, see grouped_lines

    def suggest(self, file: Path, content: Content, hint: str = "") -> Suggestion:
        best = Suggestion(None, "")
        start = self._roots
        if file.is_dir():
            start = without_folder(self._roots, file)
            if len(start) < len(self._roots):
                raise ValueError("The folder contains a target and cannot be moved")

        while True:
            shown, budget, incomplete = self._fitting(start, file, content, hint)
            answer = self._pick(file, content, shown, hint, budget, incomplete)

            if answer.folder is None:
                # keep the folder found one level up, if any
                return best if best.folder else answer

            if answer.folder.label not in incomplete:
                return answer

            # Not all subfolders did fit into the request: look into them now.
            best = answer
            start = [answer.folder]

    def _fitting(
        self, start: list[Folder], file: Path, content: Content, hint: str
    ) -> tuple[list[Folder], int, set[str]]:
        """The folders to offer, how many of them per request fit into the context, and
        the labels of those with subfolders which are not offered."""
        empty = build_prompt(self._prompt, file, content, self._targets, [], hint)
        titles = "".join(f"{target.name}{target.description}" for target in self._targets)
        # 30 more characters per target for the words around its name
        room = self.llm.room(empty + titles + MORE_NOTE) - 30 * len(self._targets)
        budget = self._budget
        while True:
            shown = visible_folders(start, budget, hint)
            visible = set(shown)
            incomplete = {
                folder.label for folder in shown if not visible.issuperset(folder.children)
            }
            lines = (
                len(f"- {folder.label}\n") + (len(MORE) if folder.label in incomplete else 0)
                for folder in shown
            )
            # the longest ones, as the list may be split into several requests
            if sum(sorted(lines, reverse=True)[:budget]) <= room or budget <= 10:
                return shown, budget, incomplete
            budget = max(10, budget * 3 // 4)
            logger.info("Too many folders for the token limit, trying %d", budget)

    def _pick(
        self,
        file: Path,
        content: Content,
        folders: list[Folder],
        hint: str,
        budget: int,
        incomplete: set[str],
    ) -> Suggestion:
        """Pick one folder; a list exceeding the budget is played as a tournament."""
        while len(folders) > budget:
            answers = [
                self._ask(file, content, folders[i : i + budget], hint, incomplete)
                for i in range(0, len(folders), budget)
            ]
            matches = [answer for answer in answers if answer.folder]
            if not matches:
                return answers[0]
            if len(matches) == 1:
                return matches[0]
            folders = [match.folder for match in matches]

        return self._ask(file, content, folders, hint, incomplete)

    def _ask(
        self,
        file: Path,
        content: Content,
        folders: list[Folder],
        hint: str,
        incomplete: set[str],
    ) -> Suggestion:
        if self._cancelled():
            raise Cancelled

        by_label = {folder.label: folder for folder in folders}
        shared, prompt = split_prompt(
            self._prompt, file, content, self._targets, folders, hint, incomplete, self._grouped
        )

        logger.info("%s: choosing from %d folders", file.name, len(folders))
        answer = self.llm.ask(
            prompt,
            content.image,
            {
                "reason": {"type": "string"},
                # The enum restricts the answer to folders which really exist.
                "folder": {"type": "string", "enum": [*by_label, NO_MATCH]},
            },
            shared,
        )
        label, reason = answer["folder"], answer["reason"]

        if label == NO_MATCH:
            return Suggestion(None, reason)
        if label not in by_label:
            raise ValueError(f"The model suggested an unknown folder: {label}")
        return Suggestion(by_label[label], reason)


def grouped_lines(labels: list[str], incomplete: Collection[str]) -> list[str]:
    """One line per parent folder with the names of its subfolders."""
    lines = []
    groups: dict[str, list[str]] = {}
    for label in labels:
        parent, _, name = label.rpartition("/")
        name += MORE if label in incomplete else ""
        if parent:
            groups.setdefault(parent, []).append(name)
        else:
            lines.append(f"- {name}")
    return lines + [f"- {parent}/: {' | '.join(names)}" for parent, names in groups.items()]


def build_prompt(*args, **options) -> str:
    return "".join(split_prompt(*args, **options))


def split_prompt(
    template: str,
    file: Path,
    content: Content,
    targets: list[Target],
    folders: list[Folder],
    hint: str = "",
    incomplete: Collection[str] = (),
    grouped: bool = False,
) -> tuple[str, str]:
    """The part which is the same for all files, usually with the folders, and the rest.

    `incomplete` are the labels of the folders with subfolders which are not offered."""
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
            if grouped:
                lines += [title, *grouped_lines(own, incomplete), ""]
            else:
                marked = (f"- {label}{MORE if label in incomplete else ''}" for label in own)
                lines += [title, *marked, ""]
    if grouped and lines:
        lines = [GROUPED_NOTE, "", *lines]
    if any(folder.label in incomplete for folder in folders):
        lines.append(MORE_NOTE)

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
    def fill(part: str) -> str:
        return re.sub(r"\{(structure|filename|text|hint)\}", lambda m: values[m[1]], part)

    # The rest starts with the first line which contains something about the file.
    first = re.search(r"\{(filename|text|hint)\}", template).start()
    cut = template.rfind("\n", 0, first) + 1
    return fill(template[:cut]), fill(template[cut:])
