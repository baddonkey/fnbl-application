# Changelog

All notable changes of FNBL. The versions follow [semantic versioning](https://semver.org), see
[Versions](ReadMe.md#versions).

## [Unreleased]

## [0.4.0] - 2026-12-29

- New command *FNBL: File Needs a Better Name* in the menu of the file manager, for one or many selected files. It opens
  them in FNBL and suggests names. Switch it on in the settings, or with `--register`. For Explorer, Finder, GNOME Files,
  Dolphin, Nemo and Caja.
- `fnbl-application FILE ...` opens exactly these files, and suggests names for them.
- Several open windows do not overwrite the settings of each other anymore.

## [0.3.0] - 2026-12-28

- FNBL also supports macOS, and is tested there.
- macOS: moving keeps the tags and comments of the Finder, resource forks and the creation date. They were lost before.
- macOS: bundles like `Demo.app` or `Letter.pages` are not offered as locations anymore, and open with their application.
  Refresh your targets once if they contain some.
- macOS: files from iCloud can be moved to network drives. It failed with "Invalid argument" before.
- macOS: files locked in the Finder are refused with a clear message, and leave no hidden copy behind.
- You can choose any folder as the location of a file yourself, also outside of the targets. Before, such a choice was
  refused, and *Accept* still used the suggestion.
- The filter for filenames finds names with accents, no matter how they are stored.

## [0.2.0] - 2026-12-28

- The folder limit per request is a setting now, with a default of 600 instead of 250.
- The maximum number of tokens is a setting now, with a default of 65536 instead of 32768.
- Folders matching the hint are offered to the LLM first, no matter where they are in the structure.
- The LLM is told which folders have more subfolders than listed, so it can look into them.
- Technical folders like `node_modules`, `cache` or `logs` are not offered to the LLM. The list is a setting.
- New mode *Names and Locations*: suggests both, and renames and moves in one step.
- The folders are at the start of every request, so Ollama does not have to process them again for each file.
- Statistics of Ollama in the status bar and the log: tokens read and written, their speed, and the time.
- *Keep folder* and `--keep-folder` are removed.
- New column with the file type. The headers of *Filename* and *Type* contain filters.
- Pressing Enter in the hint field starts the suggestion for this row.
- The log contains the prompts sent to the LLM, not only its answers.
- Right-clicking a row offers *Open File Location* and *Delete File*, which moves files to the recycle bin.
- New button to refresh the folders and files. The selection and the scroll position stay as they are, also with *F5*.

## [0.1.2] - 2026-12-27

- The manual explains how moves are checked by SHA-256.
- *Help* menu with the user manual, the third-party licenses and information about FNBL.
- Third-party software and its licenses are documented.
- PDF files are read by PDFium instead of PyMuPDF, whose license (AGPL) does not fit the one of FNBL. Values typed into
  PDF forms now reach the LLM only by the picture of the page.
- Photos are turned upright before the LLM gets them.
- Much smaller installation: only the needed part of Qt.

## [0.1.1] - 2026-12-27

- MIT License.
- Tests on GitHub for every change, and releases for version tags.

## [0.1.0] - 2026-12-27

The first version.

- **Names**: suggests better filenames, which can be edited before renaming.
- **Locations**: suggests the best folder of the targets for files and whole folders, optionally keeping the folder of
  the file.
- Hints for the LLM per row, which can be dragged to other rows.
- Several targets with descriptions, remembered subfolders and a limit of levels.
- Own prompt templates for names and locations.
- Moves verified by SHA-256, and undo for renames and moves.
- Suggesting and moving from the command line, for locations.
- User manual.
