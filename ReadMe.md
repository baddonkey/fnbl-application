<p align="center"><img src="docs/logo.png" alt="FNBL logo: a donkey with a file-editing monocle" width="220"></p>

# FNBL - Files Need Better Locations
[![CI](https://github.com/baddonkey/fnbl-application/actions/workflows/ci.yml/badge.svg)](https://github.com/baddonkey/fnbl-application/actions/workflows/ci.yml)

File your documents into the right folder with the help of a LLM, and give them better names first if needed.

> [!WARNING]
> **FNBL is in a very early alpha state.** Expect bugs, and changes which break existing settings or templates. FNBL renames
> and moves your files, so keep a backup and try it with copies first.

New to FNBL? Read the [user manual](docs/UserManual.md).

![Suggest a better name](docs/names.png)

![Suggest a better location](docs/hero-shot.png)

![Suggest both in one step](docs/both.png)

## Names and Locations

Two use cases for the same folder, switched in the toolbar. The folder and the selection stay the same. The third mode
*Names and Locations* does both in one step, see [below](#both-in-one-step).

| | Names | Locations |
|---|---|---|
| Does | renames files in their folder | moves files and folders |
| The LLM gets | the document and its date | the document and the folder structure of the targets |
| Hints, suggestions, templates | its own | its own |

*Rename* never moves and *Move* never renames. A name which was not accepted yet is shown below the filename in
*Locations*; moving uses the current name. *Undo* takes back the last step of both modes, in reverse order.

**Templates**: each mode has its own prompt templates. Choose the active one in the toolbar, edit them in the settings.

The headers of the table contain **filters**, in both modes: type a part of the name into *Filename* (*Ctrl+F*), and
tick the types to show in *Type*. Hidden files are never selected.

**Right-click** a row to open its location in the file manager, or to move files to the recycle bin. The refresh button
(*F5*, on macOS *Cmd+R*) reads the folders and files again, and keeps the selection, hints and suggestions.

On macOS, use *Cmd* instead of *Ctrl*. The recycle bin is the Trash.

A **hint** gives the LLM a direction for a single row. Press Enter in it to get the suggestion. To use it for several rows, drag the small square at its corner up
or down. Hints already there are replaced.

## Both in one step

*Names and Locations* suggests a name and a location for each file. **Accept** renames and moves the file in one step,
and *Undo* takes back both. If there is only a usable name or only a usable location, *Accept* does only this. Folders
are only moved.

It uses the active templates of both modes, and a hint of its own, which only counts for the location. The LLM is asked at least twice
per file: first for the locations of all files, then for their names.

## How Names works

1. **Open Folder**: browse the folder with the files to be renamed. Folders are listed for browsing only, they are not
   renamed.
2. **Template**: choose the prompt template in the toolbar. The default creates names like `20250418_Title.pdf`.
3. **Suggest**: the LLM gets the document and its date, and answers with a filename.
   Write something into the **hint** column first if you want to give the LLM a direction, like "use the invoice
   number". The hint takes precedence over the rules of the template.
4. **Rename**: accept the suggestion, or edit it before. You can also type a name without asking the LLM. Nothing is
   renamed before. *Undo* takes renames back until the application is closed.

The LLM is told to use the date found on the document. For documents without one it gets the creation date from the
metadata of the document or photo, otherwise the older one of the creation and modification date of the file.

Every name is checked before renaming, also a typed one:

* The extension of the file is always kept.
* Characters which are not allowed in filenames are replaced or removed.
* Names have at most 120 characters.
* Existing files are never overwritten, the new name becomes `name (1).pdf`.

The file stays in its folder and keeps its suggested location.

Templates can use these placeholders: `{text}`, `{filename}`, `{creation_date}`, `{suffix}` and `{hint}`.

## How Locations works

1. **Targets**: add one or more main folders. Each one is its own record management structure. Give it a
   short description of what belongs there, it helps the LLM to choose between the targets.
2. **Open Folder**: browse the folder with the files to be filed and its subfolders.
3. **Suggest**: the LLM gets the document and the folder structure of all targets, and picks the best
   target and subfolder.
   Write something into the **hint** column first if you want to give the LLM a direction, like "client Acme" or
   "private, not business". The hint takes precedence over the judgment of the LLM.
4. **Move**: accept the suggestion, or choose any other folder yourself, also outside of the targets. Nothing is
   moved before.
   Existing files are never overwritten (`name (1).pdf`), and *Undo* takes moves back until the application is closed.

**Folders** are listed above the files and can be suggested and moved as a whole. The LLM then only gets the names of the
files in the folder and its subfolders, not their content. Double-click a folder to open it. A folder is never merged
into an existing one with the same name, it becomes `name (1)`. Folders containing links are not moved.

On macOS, **bundles** like `Demo.app` or `Letter.pages` are moved as a whole like folders, but never offered as a
location. Double-click opens them with their application.

Moving is safe: the file is copied, the SHA-256 of the copy is compared with the source, and only then the source
is removed. If anything fails, the source stays where it is. *Undo* works the same way. On macOS, the tags and comments of
the Finder and the creation date are kept as well. Files locked in the Finder are not moved.

The LLM can only answer with folders which exist, or with "no suitable folder".

The subfolders of a target are read once when adding it, and remembered in `~/.fnbl-application/structures`. After
creating, renaming or deleting folders, use the refresh button of the target, or *Refresh All*, in the *Targets* dialog.

**Levels** limits per target how deep the LLM looks: 5 levels of subfolders by default, so it does not get lost in deep
folders like unpacked software. Changing it needs no refresh. You can still choose a deeper folder yourself.

**Folders to ignore** in the settings is a list of names which are never offered to the LLM, including their subfolders,
in all targets: technical ones like `node_modules`, `cache`, `logs` or `debug` by default. Upper and lower case do not
matter, and `*` stands for any characters. Changing it needs no refresh. Hidden folders starting with `.` or `$` are
always skipped.

Structures with more than 600 folders do not fit into one request. They are walked top-down: first the upper
levels, then the subfolders of the chosen folder. This takes additional requests per file. Folders matching the hint
are offered first, wherever they are; they get up to a quarter of the list.

The status bar shows what Ollama reports about the last suggestions: tokens read and written, tokens per second, and the
time. The log contains it for every request.

Ollama does not process the start of a prompt again if it is the same as in the previous request. So the folders are sent
first, and everything about the file afterwards. Keep `{structure}` before the other placeholders in your own templates to
profit from it. FNBL asks Ollama to keep the model loaded for 30 minutes.

Both limits are in the settings: the **folders** per request, and the **tokens** (the context size `num_ctx`, 65536 by
default). FNBL sends the context size with every request, so the one configured in Ollama does not matter. It only asks
for as much as a prompt needs, and offers fewer folders if they would exceed the tokens. More tokens need more memory on
the computer running Ollama.

Templates can use these placeholders: `{structure}`, `{text}`, `{filename}` and `{hint}`.

## What the LLM sees of a file

The same in both modes, except that folders are only used in *Locations*.

| Files | What the LLM sees |
|---|---|
| Folders | the names of the files below, a selection if there are many |
| PDF | first page as image, and its text |
| PNG, JPEG | the image |
| TXT, MD, CSV, LOG, JSON, XML | the beginning of the text |
| Others (Office, mail, ...) | the beginning of the text extracted by Tika (requires Java), otherwise only the filename |

FNBL runs its own Tika server: started when the first such file is processed, reachable only from this
computer (`127.0.0.1`, a free port), and stopped with the application. It is not shared with other applications. The server
(about 75 MB) is downloaded once to `~/.fnbl-application/tika`.

## Setup

FNBL runs on Windows, Linux and macOS. It requires Python 3.12+ and [Ollama](https://ollama.com) with a vision model:

```shell
ollama pull qwen3-vl:4b-instruct-q8_0
pip install -e .
```

## Run

```shell
python main.py
```

```shell
fnbl-application
```

Without GUI, for locations only, using the targets and settings of the application:

```shell
fnbl-application -f document.pdf          # only print the suggestion
fnbl-application -f document.pdf --move   # move the file as well
```

Open exactly these files in the window, and suggest better names for them:

```shell
fnbl-application scan_0001.pdf scan_0002.pdf
fnbl-application --files-from list.txt    # one per line, - for standard input
```

### In the menu of the file manager

*FNBL: File Needs a Better Name* does the same for all files selected in Explorer (Windows), Finder (macOS), GNOME Files,
Dolphin, Nemo or Caja (Linux). Switch it on in the settings, or with:

```shell
fnbl-application --register
fnbl-application --unregister   # also before uninstalling FNBL
```

It is only added for the current user. After moving FNBL or its Python environment, register it again.

Settings, targets and the log (including all renames and moves, and the prompts and answers of the LLM) are in `~/.fnbl-application`.

Add `--hint "client Acme"` to give a direction.

## Test

```shell
pip install -e .[dev]
pytest
```

GitHub runs the tests on Windows, Linux and macOS for every push to `main` and every pull request. They need neither Ollama nor Java.

## Deploy

```shell
pyside6-deploy --init
pyside6-deploy
```

## Versions

FNBL uses [semantic versioning](https://semver.org), `MAJOR.MINOR.PATCH`. The [changelog](CHANGELOG.md) lists what changed.

| Part | Increased when |
|---|---|
| MAJOR | something existing stops working as before: settings, templates or placeholders, or command line options |
| MINOR | there is something new, and everything existing still works |
| PATCH | only bugs were fixed |

As long as MAJOR is 0, a new MINOR version may also break something.

The version is shown in the window title and by `fnbl-application --version`. To release a new one:

1. Change `__version__` in `fnbl_backend/__init__.py`. This is the only place in the code.
2. In `CHANGELOG.md`, move the entries of *Unreleased* below a heading with the new version and the date.
3. Run the tests, commit, and tag the commit: `git tag -a v0.2.0 -m "FNBL 0.2.0"`.
4. Push both: `git push --follow-tags`. GitHub runs the tests, and then creates the release with the package and the entries
   of the changelog. It fails if the tag and `__version__` differ.

## License

FNBL is under the [MIT License](LICENSE). The software of others it uses, with all licenses, is listed in
[Third-party software](FnblApp/legal/ThirdParty.md), also available in the application at *Help*.

The package contains none of the libraries. The result of *Deploy* does, so distribute it together with the folder
`FnblApp/legal`, and keep Qt as separate files (`mode = "standalone"`), as the LGPL requires that users can replace it.

After changing a dependency, update `ThirdParty.md` and run `python tools/collect_licenses.py`. The tests fail if a library
is missing there, or if its license requires the GPL.

## Resources
* Icons: https://lucide.dev/icons
* Sample files in `samples`: 39 images and 4 PDFs from [Wikimedia Commons](https://commons.wikimedia.org), all in the public domain
  or under [CC0](https://creativecommons.org/publicdomain/zero/1.0/). 36 of the images are reduced in size, everything else is unchanged.
  Thanks to their authors:

<details>
<summary>Sample files, authors and licenses</summary>

| File | Author | License |
|---|---|---|
| [Computer (magazine) - Dec 1975 Byte advert.jpg](https://commons.wikimedia.org/wiki/File:Computer_%28magazine%29_-_Dec_1975_Byte_advert.jpg) | IEEE Computer Society | Public domain |
| [First Computer Bug, 1947.jpg](https://commons.wikimedia.org/wiki/File:First_Computer_Bug,_1947.jpg) | Courtesy of the Naval Surface Warfare Center, Dahlgren, VA., 1988. | Public domain |
| [Apollo Guidance Computer block diagram.png](https://commons.wikimedia.org/wiki/File:Apollo_Guidance_Computer_block_diagram.png) | NASA | Public domain |
| [IBM 7030 Stretch computer photo at National Cryptologic Museum.agr.jpg](https://commons.wikimedia.org/wiki/File:IBM_7030_Stretch_computer_photo_at_National_Cryptologic_Museum.agr.jpg) | ArnoldReinhold | Public domain |
| [Commodore-64-Computer-FL.jpg](https://commons.wikimedia.org/wiki/File:Commodore-64-Computer-FL.jpg) | Evan-Amos | Public domain |
| [1997 computer 2.jpg](https://commons.wikimedia.org/wiki/File:1997_computer_2.jpg) | Samiknoov | CC0 |
| [Computer motherboard 4.jpg](https://commons.wikimedia.org/wiki/File:Computer_motherboard_4.jpg) | Kurt Kaiser | CC0 |
| [Computer motherboard 13.jpg](https://commons.wikimedia.org/wiki/File:Computer_motherboard_13.jpg) | Kurt Kaiser | CC0 |
| [Computer motherboard 9.jpg](https://commons.wikimedia.org/wiki/File:Computer_motherboard_9.jpg) | Kurt Kaiser | CC0 |
| [A computer at the Science Museum.jpg](https://commons.wikimedia.org/wiki/File:A_computer_at_the_Science_Museum.jpg) | Robert-brook | CC0 |
| [Naval Digital Computer Newsletter UNIVAC Magnetic Computer.png](https://commons.wikimedia.org/wiki/File:Naval_Digital_Computer_Newsletter_UNIVAC_Magnetic_Computer.png) | US Air Force | Public domain |
| [Human computers - Dryden.jpg](https://commons.wikimedia.org/wiki/File:Human_computers_-_Dryden.jpg) | NACA (NASA) | Public domain |
| [A computer at the Science Museum (2020).jpg](https://commons.wikimedia.org/wiki/File:A_computer_at_the_Science_Museum_%282020%29.jpg) | Robert-brook | CC0 |
| [Mattel-Aquarius-Computer-FL.png](https://commons.wikimedia.org/wiki/File:Mattel-Aquarius-Computer-FL.png) | OliverGalvin | CC0 |
| [Vitamine-lab.JPG](https://commons.wikimedia.org/wiki/File:Vitamine-lab.JPG) | Rafael Ortega Díaz | Public domain |
| [1997 computer.jpg](https://commons.wikimedia.org/wiki/File:1997_computer.jpg) | Samiknoov | CC0 |
| [ComputerMouseCloseup3.jpg](https://commons.wikimedia.org/wiki/File:ComputerMouseCloseup3.jpg) | Raysonho @ Open Grid Scheduler / Grid Engine | CC0 |
| [PIA00271 Venus (Computer Simulated Global View of the Northern Hemisphere).jpg](https://commons.wikimedia.org/wiki/File:PIA00271_Venus_%28Computer_Simulated_Global_View_of_the_Northern_Hemisphere%29.jpg) | NASA/JPL | Public domain |
| [Ban Wiki -16 Juli 2025, Sala di computer @BNA, Oranjestad.jpg](https://commons.wikimedia.org/wiki/File:Ban_Wiki_-16_Juli_2025,_Sala_di_computer_@BNA,_Oranjestad.jpg) | Ginelly.Q | CC0 |
| [Cat using computer.jpg](https://commons.wikimedia.org/wiki/File:Cat_using_computer.jpg) | Jeanne boleyn | Public domain |
| [Computer collection.jpg](https://commons.wikimedia.org/wiki/File:Computer_collection.jpg) | Prolete | CC0 |
| [Computer.jpg](https://commons.wikimedia.org/wiki/File:Computer.jpg) | Angelogwologeorge | CC0 |
| [IBM 1800 computer at Exxon Research and Engineering Company laboratory 1971.jpg](https://commons.wikimedia.org/wiki/File:IBM_1800_computer_at_Exxon_Research_and_Engineering_Company_laboratory_1971.jpg) | Courtesy of Science History Institute, No Known Copyright | Public domain |
| [Computer OS Structure.jpg](https://commons.wikimedia.org/wiki/File:Computer_OS_Structure.jpg) | Bondigoldwiki | CC0 |
| [Commodore-64-Computer-BL.jpg](https://commons.wikimedia.org/wiki/File:Commodore-64-Computer-BL.jpg) | Evan-Amos | Public domain |
| [ComputerCraft CraftOS 1.8.png](https://commons.wikimedia.org/wiki/File:ComputerCraft_CraftOS_1.8.png) | Ogidya | Public domain |
| [Part of the Pilot ACE computer.jpg](https://commons.wikimedia.org/wiki/File:Part_of_the_Pilot_ACE_computer.jpg) | Robert-brook | CC0 |
| [RECOMP II Brochure Jun59-pages-1.png](https://commons.wikimedia.org/wiki/File:RECOMP_II_Brochure_Jun59-pages-1.png) | Autonetics | Public domain |
| [Computer programming class.jpg](https://commons.wikimedia.org/wiki/File:Computer_programming_class.jpg) | Wikideas1 | CC0 |
| [Computer mouse with Kenyan pattern illustration.png](https://commons.wikimedia.org/wiki/File:Computer_mouse_with_Kenyan_pattern_illustration.png) | Francis Akuka for the Wikimedia Foundation. | CC0 |
| [Audio-TRS-Mini-Plug.jpg](https://commons.wikimedia.org/wiki/File:Audio-TRS-Mini-Plug.jpg) | Evan-Amos | Public domain |
| [Univac 1105 with Ferranti Tape Reader.jpg](https://commons.wikimedia.org/wiki/File:Univac_1105_with_Ferranti_Tape_Reader.jpg) | U.S. Census Bureau employees | Public domain |
| [IBM 7950 HARVEST system at National Cryptologic Museum.agr.jpg](https://commons.wikimedia.org/wiki/File:IBM_7950_HARVEST_system_at_National_Cryptologic_Museum.agr.jpg) | ArnoldReinhold | Public domain |
| [Black Computer keyboard.jpg](https://commons.wikimedia.org/wiki/File:Black_Computer_keyboard.jpg) | Samiknoov | CC0 |
| [Computer hacked eighth day event proposal.jpg](https://commons.wikimedia.org/wiki/File:Computer_hacked_eighth_day_event_proposal.jpg) | Tamatak 'v chamatak ki | Public domain |
| [Woman inspecting FOSDIC film.jpg](https://commons.wikimedia.org/wiki/File:Woman_inspecting_FOSDIC_film.jpg) | U.S. Census Bureau employees | Public domain |
| [PC portable intérieur Carrier Alexis GB1 site web.jpg](https://commons.wikimedia.org/wiki/File:PC_portable_int%C3%A9rieur_Carrier_Alexis_GB1_site_web.jpg) | Alex0967 | CC0 |
| [PIA00270 Venus (Computer Simulated Global View Centered at 90 Degrees East Longitude).jpg](https://commons.wikimedia.org/wiki/File:PIA00270_Venus_%28Computer_Simulated_Global_View_Centered_at_90_Degrees_East_Longitude%29.jpg) | NASA/JPL | Public domain |
| [Cat on laptop yawning.jpg](https://commons.wikimedia.org/wiki/File:Cat_on_laptop_yawning.jpg) | acebrand | CC0 |
| [PD-Australia template timelines -- non-government photos and computer programs.pdf](https://commons.wikimedia.org/wiki/File:PD-Australia_template_timelines_--_non-government_photos_and_computer_programs.pdf) | SCHolar44 | CC0 |
| [A computer science version of Gödel's theorem (IA computersciencev00macl).pdf](https://commons.wikimedia.org/wiki/File:A_computer_science_version_of_G%C3%B6del%27s_theorem_%28IA_computersciencev00macl%29.pdf) | MacLennan, Bruce J. | Public domain |
| [Computer security (IA computersecurity8002roba).pdf](https://commons.wikimedia.org/wiki/File:Computer_security_%28IA_computersecurity8002roba%29.pdf) | Roback, Edward A. | Public domain |
| [Smith's butterfat computer .. (IA smithsbutterfatc02smit).pdf](https://commons.wikimedia.org/wiki/File:Smith%27s_butterfat_computer_.._%28IA_smithsbutterfatc02smit%29.pdf) | Smith, J. F. (J. Frank), 1866- | Public domain |

</details>

## Models tested
* qwen3-vl:4b-instruct-q8_0
* qwen3-vl:30b-a3b-instruct
* qwen3-vl:2b-instruct-q8_0