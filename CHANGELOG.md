# Changelog

All notable changes of FNBL. The versions follow [semantic versioning](https://semver.org), see
[Versions](ReadMe.md#versions).

## [Unreleased]

- The manual explains how moves are checked by SHA-256.
- PyMuPDF has a fixed version, so GitHub can report known vulnerabilities of it.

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
