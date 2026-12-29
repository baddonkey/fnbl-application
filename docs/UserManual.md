<p align="center"><img src="logo.png" alt="FNBL logo: a donkey with a file-editing monocle" width="220"></p>

# FNBL User Manual

FNBL helps you to tidy up files. An LLM (a language model such as those behind chat assistants) reads each document and
suggests

* a **better name**, for example `20250418_Example_Ltd_Invoice_1001.pdf` instead of `scan_0001.pdf`, and
* a **better location**, the folder of your filing structure where the document belongs.

You decide about every suggestion. Nothing is renamed or moved before you click *Rename* or *Move*.

**Contents**

1. [First steps](#1-first-steps)
2. [The window](#2-the-window)
3. [Better names](#3-better-names)
4. [Better locations](#4-better-locations)
5. [Hints](#5-hints)
6. [Names and locations](#6-names-and-locations)
7. [Undo](#7-undo)
8. [Targets](#8-targets)
9. [Settings and templates](#9-settings-and-templates)
10. [Supported files](#10-supported-files)
11. [Troubleshooting](#11-troubleshooting)

## 1. First steps

FNBL needs [Ollama](https://ollama.com), the program which runs the LLM, on your computer or on another one in your
network. The [ReadMe](../ReadMe.md#setup) describes the installation of both.

1. Start FNBL.
2. Click the gear at the top right. Enter the address of Ollama and the name of the model, and click *OK*.
   If Ollama runs on your own computer, the address is already right.
3. Click *Open Folder* and choose the folder you want to tidy up. FNBL opens it again at the next start.
4. To move files, also click *Targets* and add at least one main folder of your filing structure, see
   [Targets](#8-targets). You do not need this to rename files.

![The general settings](manual/settings-general.png)

Your documents are sent to the Ollama address in the settings, and nowhere else.

**On macOS**, use *Cmd* wherever this manual says *Ctrl*, and *Cmd+R* instead of *F5*. The recycle bin is the Trash. macOS may
ask whether FNBL, or the terminal you started it from, may access folders like *Documents* or *Downloads*. Allow it, as
FNBL cannot read or move the files there otherwise.

## 2. The window

![The window with numbers](manual/overview.png)

| | | |
|---|---|---|
| 1 | **Open Folder** and **⟳** | Chooses the folder to work on, and reads it again |
| 2 | **Names / Locations / Names and Locations** | Switches between renaming, moving, and both in one step. Folder and selection stay the same |
| 3 | **Template** | The instructions for the LLM, see [Settings and templates](#9-settings-and-templates) |
| 4 | **Targets** | The main folders of your filing structure. Not shown in *Names* |
| 5 | **Suggest / Move Selected** | Work on all selected rows. In *Names* it is *Rename Selected*, in *Names and Locations* *Accept Selected*. If the window is narrow, they are called *Suggest* and *Accept* |
| 6 | **Undo** | Takes back the last step |
| 7 | **Settings** and **Help** | *Help* opens this manual in the browser, and shows the version and the licenses |
| 8 | **Folder tree** | Click a name to show its content, click the arrow to open or close it |
| 9 | **Filename** and **Type** | Folders first, then files. Double-click opens the file or folder. The headers are also filters, see below |
| 10 | **Hint** | Tells the LLM something it cannot know, see [Hints](#5-hints) |
| 11 | **Suggestion** | The better name or location, with a reason for locations |
| 12 | **Actions** | Work on this row only |
| 13 | **Status bar** | The result of the last action, and on the right how many tokens Ollama read and wrote for the last suggestions, how fast, and how long it took |

**Selecting several rows:** click a filename, then hold *Ctrl* to add single rows, or *Shift* to select everything in
between. *Ctrl+A* selects all rows.

**Showing only some files:** the headers of the table contain two filters, which also work together.

* **Filename**: type a part of the name, for example `invoice`. *Ctrl+F* jumps there, *Esc* shows all names again.
* **Type**: click it and tick one or more types, for example *PDF* and *PNG*. *Show all types* removes the ticks.

![Only the PDF files](manual/filter.png)

The status bar shows how many files are visible. Hidden files keep their hints and suggestions, but are never selected.
So *Ctrl+A* followed by *Suggest Selected* only works on what you see. The filters stay when you open another folder or
switch between *Names* and *Locations*.

**Right-click a row** for more:

* **Open File Location** shows the file or folder in the file manager.
* **Delete File** moves the file to the recycle bin, after asking you. If several files are selected and you right-click one
  of them, it deletes all of them. Folders are never deleted. *Undo* does not bring deleted files back, but you can restore
  them from the recycle bin. Where there is none, as on some network drives, the files stay where they are.

![The menu of a row](manual/context-menu.png)

**New files do not show up?** Click **⟳** next to *Open Folder*, or press *F5*. FNBL reads the folders on the left and the
files on the right again. The open folder, the selected rows, hints and suggestions stay as they are.

## 3. Better names

![Suggested names](manual/names.png)

1. Click **Names** at the top.
2. Click *Suggest* in a row, or select several files and click *Suggest Selected*.
3. Check the new name. You can change it directly in the field.
4. Click *Rename*, or *Rename Selected* for all selected files.

You can also type a new name yourself, without asking the LLM. The **✕** button discards a new name.

While the LLM is working, a window shows the progress. *Cancel* stops after the current file, and the suggestions made so
far are kept.

![The progress](manual/progress.png)

### Directly from the file manager

You can also start with the files in Explorer, Finder or the file manager of Linux. Switch it on once: click the gear, tick
*Show "FNBL: File Needs a Better Name" in the menu of files*, and click *OK*.

1. Select one or many files, right-click them, and choose **FNBL: File Needs a Better Name**.
   * **Windows 11**: it is below *Show more options*. *Shift* and right-click shows it immediately.
   * **macOS**: it is below *Quick Actions* or *Services*. If it is missing, switch it on in *System Settings > Keyboard >
     Keyboard Shortcuts > Services*.
   * **GNOME Files** and **Caja**: it is below *Scripts*.
2. FNBL opens with only these files, all of them selected, and asks the LLM for names.
3. Check the names, and click *Rename Selected*. Nothing is renamed before.

Folders in the selection are ignored. *Open Folder* leaves the chosen files and shows a folder again.

**Good to know**

* The file stays in its folder.
* The extension, like `.pdf`, is always kept, even if you delete it in the field.
* If the name is already taken, the file becomes `name (1).pdf`. Existing files are never overwritten.
* Folders are only listed so that you can open them. They cannot be renamed.
* Check the date in the name. If the document shows no complete date, the LLM usually takes the date of the file.

## 4. Better locations

![Suggested locations](manual/locations.png)

1. Click **Locations** at the top.
2. Click *Suggest* in a row, or select several rows and click *Suggest Selected*.
3. Check the suggestion. The first name is the target, followed by its folders. The line below is the reason.
4. Click *Move*, or *Move Selected* for all selected rows.

If you prefer another folder, click the folder symbol at the end of the row and choose one. It does not have to be
within your targets, they only limit what the LLM can suggest.
The **✕** button discards a suggestion.

### What the results mean

![Results without a new location](manual/results.png)

| Result | Meaning |
|---|---|
| A bold location | Ready to be moved |
| **No suitable folder** | The LLM found no matching folder. Give a hint, or choose the folder yourself |
| **Already in the right place** | The file is in the suggested folder already |
| **No suggestion**, in red | Something went wrong. The line below tells what |

### Moving whole folders

Folders are listed above the files and can be moved with everything in them. The LLM then only gets the names of the files
in the folder, not their content. If the new location already has a folder with the same name, the moved one becomes
`name (1)`; the two are not merged.

### Is moving safe?

Yes. FNBL moves every file in three steps, also those in a folder:

1. It copies the file to the new location.
2. It calculates the **SHA-256 checksum** of the original and of the copy, and compares them. This is a kind of
   fingerprint: if only a single bit differs, the checksums differ as well.
3. Only if they are equal, it removes the original.

If anything goes wrong, the original stays where it is, and the row shows the reason. Existing files are never
overwritten. *Undo* checks the files in the same way. The log contains the checksum of every file moved on its own.

On macOS, the tags and comments of the Finder and the creation date move along, unless the other drive cannot store
them. Apps and documents which are really folders, like `Letter.pages`, are moved as a whole.

## 5. Hints

A hint tells the LLM what it cannot know from the document. It is more important than the judgment of the LLM.

| For names | For locations |
|---|---|
| use the invoice number | client Sample AG |
| write the title in English | private, not business |

Type the hint and press **Enter** to get a suggestion for this row, or click *Suggest* afterwards. *Names*, *Locations* and *Names and Locations* have separate hints.

**Copy a hint to other rows:** drag the small blue square at the corner of the hint up or down. The rows with a blue frame
get the hint when you release the mouse. Hints which are already there are replaced.

![Dragging a hint](manual/hint-drag.png)

Hints and suggestions which you have not accepted are lost when you open another folder or close FNBL.

## 6. Names and locations

If a file needs a better name and a better location, click **Names and Locations** at the top.

![A name and a location for each file](manual/both.png)

1. Click *Suggest* in a row, or select several and click *Suggest Selected*. The LLM first chooses the locations of all
   files, and then their names.
2. Check both. You can change the name in the field, and choose another folder with the folder button.
3. Click *Accept*. The file is renamed and moved in one step, and *Undo* takes back both.

If there is only a new name or only a new location, *Accept* does just this. Folders are moved, but not renamed. The hint
only counts for the location, use *Names* to give one for the name. The toolbar shows the templates of both.

You can also do it in two separate steps:

1. Suggest and accept the new names in **Names**.
2. Switch to **Locations**. The same folder and the same rows are still selected.
3. Suggest and accept the locations.

If you forgot to accept a name, *Locations* shows it in orange below the filename:

![Names which were not accepted yet](manual/open-names.png)

*Move* does not rename. If you move such a file, it keeps its current name, and the open new name is lost. Switch back to
*Names* and click *Rename* first if you want to use it.

## 7. Undo

The *Undo* button takes back the last step, and with further clicks the ones before. It says what comes next:
*Undo Rename*, *Undo Move*, or *Undo Rename and Move*. What you renamed or moved together is also taken back together.

Undo works until you close FNBL. It does not bring back hints or suggestions.

## 8. Targets

A target is the main folder of a filing structure, for example one for the office and one for your private documents.

![The targets](manual/targets.png)

* **Add Target**: choose the main folder. FNBL reads its subfolders and remembers them.
* **Name**: how the target is called in the suggestions.
* **Description**: what belongs there. It helps the LLM to choose the right target, so it is worth filling in as soon as
  you have more than one.
* **Levels**: how deep the LLM looks into the subfolders. Choose fewer levels if it suggests folders which are too deep.
  You can still choose deeper folders yourself.
* **⟳** reads the subfolders of a target again, **Refresh All** those of all targets. Do this after you created, renamed
  or deleted folders outside of FNBL.
* **✕** removes the target from the list. The folder itself is not touched.

## 9. Settings and templates

The tab *General* contains the address of Ollama, the model, and what the LLM gets:

* **Maximum number of folders per request**: how many folders the LLM can choose from at once. If your targets have
  more, FNBL offers the upper levels first, and then the subfolders of the chosen folder. Folders matching your hint
  come first. A higher number needs fewer requests, but small models choose less reliably from long lists.
* **Maximum number of tokens**: how much the LLM can read at once. FNBL only uses as many as needed, and offers fewer
  folders if they do not fit. Choose a lower number if the computer running Ollama has too little memory.
* **Folders to ignore**: names of folders which the LLM never suggests, including their subfolders, such as
  `node_modules`, `cache` or `logs`. Separate them by commas. `*` stands for any characters, upper and lower case do not
  matter. You can still choose such a folder yourself.

A template contains the instructions for the LLM. *Names* and *Locations* have their own templates, each with its own tab
in the settings. Choose the one to use in the toolbar.

![The templates for names](manual/settings-names.png)

You do not have to change them. But you can, for example, add a template *Invoices* which always names files by
date, company and invoice number:

1. Open the settings and the tab *Names*.
2. Enter a name for the new template and click *Add Copy*. It starts with the text shown below.
3. Change the text, and click *OK*.
4. Choose the new template in the toolbar.

Words in braces are placeholders which FNBL fills in, like `{text}` for the text of the document. Each tab lists the ones
you can use. *Reset* restores the original text of the template *Default*, which cannot be deleted.

## 10. Supported files

| Files | What the LLM gets |
|---|---|
| PDF | The first page as a picture, and its text |
| PNG, JPEG | The picture |
| TXT, MD, CSV, LOG, JSON, XML | The beginning of the text |
| Word, Excel, mails and others | The beginning of the text. This requires Java |

If a file cannot be read this way, the LLM only gets its filename. A hint is especially useful then.

## 11. Troubleshooting

| Problem | Solution |
|---|---|
| **Ollama is not reachable at ...** | Check that Ollama is running, and the address in the settings |
| **Ollama: model ... not found** | Check the name of the model in the settings, or install it with `ollama pull` |
| The first suggestion takes long | Ollama has to load the model first. The following ones are faster |
| Bad locations | Add descriptions to the targets, give a hint, or choose fewer levels |
| A folder is never suggested | Refresh the target in *Targets*, choose more levels, check the *Folders to ignore* in the settings, or use a word of its name as the hint |
| Names are too long, or have the wrong format | Change the template for names |
| **Target "..." is not available** | Connect the drive or network, then try again |
| **The folder is in use** | Close the files of this folder in other programs, then move it again |
| **... is locked** (macOS) | Select it in the Finder, choose *File > Get Info*, and remove the tick at *Locked* |
| macOS denies access to a folder | Allow it in *System Settings > Privacy & Security > Files and Folders*, then start FNBL again |
| Apps are suggested as locations (macOS) | Refresh the target in *Targets*, it was read by an older version |
| The command in the menu of the file manager does nothing | FNBL was moved or updated. Switch the command on again in the settings |
| **The PDF is password protected** | FNBL cannot read it. Type the name or choose the location yourself |
| A folder like `.fnbl-1a2b3c4d` is left over | A move was interrupted, for example by a power cut. **Look into it before you delete it, it may contain your original files** |

FNBL logs all renames and moves in the file `app.log`, in the folder `.fnbl-application` of your user folder.
The log also contains every prompt sent to the LLM, including the text taken from the document, and the answer to it.
