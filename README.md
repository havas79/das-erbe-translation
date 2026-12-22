# Das Erbe Studio: User Manual

*Das Erbe Studio* is a desktop tool for *Das Erbe* (1992, DOS). It has a dark theme and three tabs:

- **Translator:** translate every text string of the game into another language.
- **Assets:** view the game's images, export them as PNG and import edited PNGs back.
- **Bug fixes:** choose which bugs of the original program to fix in the DOS game.

**Build game** combines your translation, edited images and chosen fixes into a complete, playable DOS game. It runs in DOSBox like the original, and in the *Das Erbe* Python engine.

---

## Contents

1. [Requirements and installing](#1-requirements-and-installing)
2. [Starting the Studio](#2-starting-the-studio)
3. [The two folders](#3-the-two-folders)
4. [The main window](#4-the-main-window)
5. [Translator](#5-translator)
6. [Building the game](#6-building-the-game)
7. [Bug fixes](#7-bug-fixes)
8. [Assets](#8-assets)
9. [Keyboard shortcuts](#9-keyboard-shortcuts)
10. [Files the Studio reads and writes](#10-files-the-studio-reads-and-writes)
11. [Using your work with the Python engine](#11-using-your-work-with-the-python-engine)
12. [Typical workflows](#12-typical-workflows)
13. [Troubleshooting](#13-troubleshooting)
14. [Package contents](#14-package-contents)

---

## 1. Requirements and installing

- **Python 3**, standard library only; nothing has to be installed with pip.
- **tkinter**, which comes with Python on Windows and macOS. On Debian or Ubuntu Linux, install it with:
  ```
  sudo apt install python3-tk
  ```
- **The original German release** of the game: `ERBE.EXE`, `ERBE.GAM` and the `GRAFIK/` folder.


## 2. Starting the Studio

You can double-click `erbe_studio.py`, or start it from a terminal:

```
python3 erbe_studio.py
python3 erbe_studio.py "/path/to/original/Das Erbe"
```

- **Choosing the game folder.** The optional argument is the original game folder. Without it, the Studio opens the folder it used last time. On the very first start, a folder dialog asks for it.
- **Starting with the English translation.** If you have never opened a table yourself, the bundled `translations.py` is loaded at the first start. You begin with the complete English translation, which you can edit or replace.

## 3. The two folders

The Studio works with two folders, shown at the top of the window:

| Folder | What it is | Changed by the Studio? |
|---|---|---|
| **Original game** | The German release: `ERBE.EXE`, `ERBE.GAM`, `GRAFIK/` | **Never.** It is only read |
| **Output folder** | Where your game is built and your edited images are stored | Yes |

- **Changing them.** Use the **Change...** button next to each folder.
- **The Original game folder** must hold the original German `ERBE.EXE`. An `ERBE.EXE` that is already translated (the English patch, or an earlier Studio build) is refused, because translations are always built from the original.
- **The Output folder** is asked for the first time you build or import an image. It must not be the original game folder.
  - It becomes a **complete game**: whatever is missing is copied from the original.
  - Copying never overwrites an edited image or the built EXE.
  - You can start the output folder in DOSBox, or point the [**Python engine**](https://github.com/havas79/das-erbe-python-engine) at it, at any time.

## 4. The main window

- **Top bar**, visible from every tab:
  - *Original game* and *Change...*
  - *Output folder* and *Change...*
  - **Build game... (Ctrl+B)** on the right
- **Tabs:** Translator, Assets, Bug fixes.
- **Status bar** at the bottom: what just happened, such as how many strings were found, which table was loaded, or where an image was exported.

The Studio remembers both folders, the translation table, your bug-fix choices and the last PNG folder between sessions (see [section 10](#10-files-the-studio-reads-and-writes)). When you close the window with unsaved translation changes, it asks whether to save them first.

## 5. Translator

### The string list

The upper part of the tab lists every translatable string of the game: verbs, object names, messages, BTX computer pages, the title credits and the interface text.

- **Two columns:** *German original* on the left, *Translation* on the right. Line breaks are shown as ↵.
- **Row colours** show the state of each string:

  | Colour | Meaning |
  |---|---|
  | Grey | Not translated yet: the game will show the German text |
  | White | Translated, no problems |
  | Orange | Translated, with a warning |
  | Red | Translated, with an error: the build is refused until it is fixed |

- **Show** filters the list:

  | Filter | Shows |
  |---|---|
  | All | Every string |
  | Untranslated | Strings with no translation yet |
  | Problems | Strings with an error or a warning |
  | Verbs / UI | The eight verbs and the interface text |
  | Object names | Names of objects, people and places |
  | Messages | What the game says when you do something |
  | BTX pages | The pages of the computer's BTX service |
  | Title credits | The pages of credits on the title screen |
  | In place | The 9 strings that are translated in place (see *Checks*) |

- **Find** searches the German and the translated text. Type and press Enter, or click *Find*. You can also type a data offset such as `DS:2B65` to jump to one string.
- **Right-click on a row** to *Copy German* or *Copy translation*. **Ctrl+C** in the list copies the German text.
- **Enter** in the list moves the cursor into the translation box.

### The editor

The lower part of the tab edits the selected string.

- **Two boxes side by side:**
  - **The German original** is read-only, but you can select and copy from it. Its right-click menu has *Copy*, *Select all* and *Copy all*.
  - **The translation** is where you type. Its right-click menu has *Cut*, *Copy*, *Paste*, *Select all*, plus:
    - **Copy German text here** puts the German text in the box, as a starting point.
    - **Clear translation** empties the box; the string goes back to German in the game.
- **Moving between strings:** **Ctrl+Enter** or **Alt+Down** moves to the next string, and **Alt+Up** to the previous one. Ctrl+Page Down and Ctrl+Page Up work too.
- **The heading** shows which string you are editing. On the right, the totals: translated, errors and warnings.
- **The preview strip** draws your translation in the **game's own font**, taken from `GRAFIK/FONT_VGA.LBM`, with its width in pixels. This is exactly how it will look in the game.
- **The problem line** under the preview names any error or warning for this string.

### Checks

Every translation is checked as you type:

| Level | Check |
|---|---|
| **Error** | A character the game font doesn't have. The font covers plain ASCII plus **ä ö ü Ä Ö Ü**. It has no ß (write "ss") and no other accented letters (é, à, ñ, …) |
| **Error** | An **in-place** string that is longer than the German original. Nine strings have no pointer in the program, so they can't be moved and must fit in the German string's space |
| **Error** | A **title-credit** page with more than 5 lines, or a line wider than 240 px |
| **Error** | A **BTX page** or Yes/No line wider than 320 px (the screen width) |
| **Warning** | An **inventory item** name wider than 86 px, the width of the inventory list. It still builds, but the name will be cut off or overlap |

If `FONT_VGA.LBM` is missing from the game folder, the pixel-width checks are skipped and the status bar says so.

### Writing tips

- **Trailing spaces.** You don't need to type the trailing spaces of verbs and object names. The game builds its command line ("Use Bicycle pump with Bicycle") by joining those words, so the Studio adds the spaces for you.
- **Line breaks** in messages and pages are kept as you type them. Use the preview strip to see where lines end.
- **Untranslated strings** simply stay German in the game, so you can build and test a partial translation at any time.

### Translation tables

Your translation is saved as a **table**, separate from the game:

| Button | What it does |
|---|---|
| **Open table...** | Loads a table. The current one is replaced in the list |
| **Save table** (Ctrl+S) | Saves to the table that was opened, or asks for a name the first time |
| **Save as...** | Saves under a new name |

- **Formats.** A table is either a `translations.py` file (`T = {"German": "Translation", ...}`) or a `.json` file with the same content. The `.py` format is the one the [**Python engine**](https://github.com/havas79/das-erbe-python-engine) reads.
- **Matching.** Entries are matched by their German text, so a table works with any copy of the original release.
- **Remembered.** The last table you opened or saved is loaded again at the next start.

## 6. Building the game

Click **Build game... (Ctrl+B)**, from either tab.

1. **Error check.** If any translation has an error, the build is refused. The list switches to *Problems* so you can fix the errors.
2. **Output folder.** If none is chosen yet, a dialog asks for one.
3. **Complete game.** The output folder is made into a complete game: missing files are copied from the original.
4. **ERBE.EXE and ERBE.GAM** are written into the output folder:
   - **Translated strings** are added after the program's data, and every pointer to them is redirected. German saved games therefore still load in the translated game.
   - **In-place strings** are written over the German originals.
   - **The chosen bug fixes** are applied (see [section 7](#7-bug-fixes)).
5. **Summary.** A message lists the EXE size, how many strings were moved, how many were translated in place, how many stayed German, and which bug fixes were applied.

Notes:

- **Edited images** in the output folder's `GRAFIK/` are part of the built game; nothing else has to be done for them.
- **Bundled translation.** A build with the bundled `translations.py` and no bug fixes is **byte-identical** to the released English version.
- **No translation.** A build with no strings translated but with bug fixes is the original German game, fixed.
- **Rebuilding.** Build as often as you like. Each build replaces `ERBE.EXE` and `ERBE.GAM` in the output folder.

## 7. Bug fixes

The **Bug fixes** tab lists bugs of the original DOS program that can be fixed with small changes to `ERBE.EXE` (and `ERBE.GAM`).

- **Choosing fixes.** Each fix has a checkbox, with a description of the bug and a note on what it means for saved games. All fixes are on by default, and your choice is remembered.
- **When they apply.** Ticked fixes are applied when you build, with or without a translation.
- **Safety checks.** Every fix checks the original bytes before it changes them, so a different version of the EXE is refused instead of damaged.
- **Tested.** All four bugs were reproduced in the original game, and the fixes were tested in DOSBox.

| Fix | The bug in the original | What the fix changes | Saved games |
|---|---|---|---|
| **NEW after an ending** | After any ending (won, with Lolita, or game over), NEW in the start menu fills the screen with garbage and hangs. NEW loads `ERBE.DAT`, which the program means to write at start-up but never does | `ERBE.DAT` is written with the starting state, so NEW starts a fresh game | `ERBE.DAT` is written, and rewritten, every time the game starts |
| **Attic door after loading** | A game saved in the attic after turning the radiator off can never leave the attic once loaded. The door's routine is switched off in a table that saves don't include | Saves also include that table | New saves are 8,100 bytes instead of 6,162. The fixed game and the [**Python engine**](https://github.com/havas79/das-erbe-python-engine) load both sizes; saves made before the fix keep the bug |
| **Launderette after loading** | Loading a game saved in the launderette shows garbled graphics in wrong colours. The room has no pictures of its own and relies on the street's still being in memory | The launderette names the street's picture files, so they are loaded when you enter | Applies to games started or saved with the fixed build. Walking in takes a moment longer |
| **The certificate man before he appears** | The empty spot where the man with the environmental certificate will stand can be clicked from the start, and *Examine* talks about a man who isn't there | He starts out hidden until the letter is posted | Applies to new games |

**Not offered:** these bugs would need new program code, so they can't be fixed this way. The [**Python engine**](https://github.com/havas79/das-erbe-python-engine) fixes all of them:

- the brochure reappearing in the launderette window,
- Inge's open door shown closed from inside the launderette,
- a few pixels of the hero's shoe flickering at the left edge for one frame as he walks to the launderette door.

The game's own design quirks (the flight booking, the railway menu, the *Write* verb) are left as they are.

## 8. Assets

The **Assets** tab shows every image of the game, the `GRAFIK/*.LBM` files (IFF PBM, 256 colours).

### The image list

- **File** is the file name, **Contents** says what it is, such as "Living room", "Hero" or "Interface: icons, keypad, panels". A third column says **edited** when the output folder holds an edited version.
- Rooms come in pairs: the background picture (for example `WOHNZIMM`) and its sprites (`WOHNZI_O`: doors, objects, animations).
- An edited image is always shown in place of the original.

### The preview

- **Zoom:** 1x, 2x, 3x or 4x.
- **Information line:** the file, its size, and whether it's the original or the edited version.
- **Palette:** the image's 256 colours are shown below the preview.
- **Hover** over the image to see the pixel's position, colour index and RGB value. Hover over the palette to see an entry's index and RGB.

### Exporting

- **Export PNG...** saves the selected image as a PNG.
- **Export all...** saves every image as PNG into a folder you choose. Edited images are exported in their edited form.
- Exports are **8-bit indexed PNGs with the image's own palette**, so any paint program shows the exact colours and colour indices.

### Importing an edited image

1. **Edit** the exported PNG in any paint program. Keep it the same size, and ideally keep to its palette.
2. **Select** the image in the list and click **Import PNG...**.
3. The PNG is checked:
   - **Format:** indexed, RGB, RGBA or greyscale; 8-bit, not interlaced.
   - **Size:** it must be exactly the size of the image, or it is refused.
   - **Colours:** each pixel is mapped onto the image's existing palette. Exact matches keep their index. If some pixels use colours that aren't in the palette, the Studio tells you how many and asks before changing them to the nearest palette colour.
4. The new image is written into the output folder's `GRAFIK/`. The palette and all other parts of the file are kept, so the game shows the image exactly as you see it in the preview.
   - The written file is decoded again and compared with your pixels before it replaces anything.
   - The status bar says how many pixels changed.

**Revert to original** copies the original image back over the edited one, after asking.

**Tips**

- **Keep the palette.** Import never changes an image's palette, and the game's pictures share colours with the hero and the interface, so draw only with colours already in the palette.
- **Colour 0 is transparent** in sprite images (`*_O.LBM`, the hero, and so on).
- **Text on images.** Signs and buttons with German words are images, not text strings. Translate them here, not in the Translator.

## 9. Keyboard shortcuts

| Key | Where | What it does |
|---|---|---|
| **Ctrl+B** | anywhere | Build game |
| **Ctrl+S** | anywhere | Save table |
| **Ctrl+Enter**, **Alt+Down**, Ctrl+Page Down | translation box | Next string |
| **Alt+Up**, Ctrl+Page Up | translation box | Previous string |
| **Enter** | string list | Go to the translation box |
| **Enter** | Find box | Search |
| **Ctrl+C** | string list | Copy the German text |
| **Ctrl+C / Ctrl+X / Ctrl+V / Ctrl+A** | text boxes | Copy, cut, paste, select all |
| **Right click** | list and text boxes | Copy and paste menu |

## 10. Files the Studio reads and writes

- **Reads:** the original game folder, never changed, and any tables or PNGs you open.
- **Writes:**
  - The output folder: the built `ERBE.EXE` and `ERBE.GAM`, edited images in `GRAFIK/`, and the files copied from the original.
  - Tables and PNGs where you save them.
  - `erbe_studio_settings.json`, next to `erbe_studio.py`. It holds the two folders, the last table, your bug-fix choices and the last PNG folder. If that folder is read-only, settings simply aren't remembered.
- **Nothing else:** no `__pycache__` folder, and nothing in your home folder or temporary folders. Image conversion uses no temporary files that stay behind.
- **Old settings:** a `~/.erbe_studio.json` from an early version is moved next to `erbe_studio.py` and deleted.

## 11. Using your work with the [**Python engine**](https://github.com/havas79/das-erbe-python-engine)

There are two ways:

1. **Play the built game.** Point the engine at the output folder (`python3 erbe.py --game OUTPUT`). It shows the build's translated text and edited images, with no question asked. The fixes that the engine has itself apply as well.
2. **Use the table on the original game.** Copy your `translations.py` next to `erbe.py`. When the engine runs the original German game, it asks at start whether to use the text from that table. Edited images are not used this way; they need a build.

## 12. Typical workflows

**Translate the game into another language**

1. Start the Studio and choose the original game folder.
2. Start an empty table: make a text file containing just `T = {}`, name it for example `translations_fr.py`, and load it with **Open table...**. (Or keep the English table loaded and overwrite it string by string, after *Save as...* under a new name.)
3. Work through the list with **Show: Untranslated**, using Ctrl+Enter to move on. Save often with Ctrl+S.
4. Check **Show: Problems** and fix every red row.
5. In the **Assets** tab, export the images with German words, edit them and import them back.
6. **Build game**, then test the output folder in DOSBox or the [**Python engine**](https://github.com/havas79/das-erbe-python-engine).

**Fix the original German game without translating it**

1. **Open table...** an empty table (a file containing just `T = {}`).
2. Tick the fixes you want in **Bug fixes**.
3. **Build game.** The output folder holds the German game, fixed.

**Make the English version with bug fixes**

1. Keep the bundled `translations.py` loaded.
2. Tick the fixes you want.
3. **Build game.**

## 13. Troubleshooting

| Message or problem | What to do |
|---|---|
| "This ERBE.EXE is already a translated build" | Choose the folder of the original German release; translations are always built from it |
| "No ERBE.EXE in …" | Choose the folder that contains `ERBE.EXE` and `GRAFIK/` |
| "Choose a different folder: the original game stays untouched" | The output folder must not be the original game folder |
| "N translations have errors" on Build | The list now shows *Problems*; fix every red row, then build again |
| A name is orange | It's wider than the inventory list; shorten it if you can |
| "the game font has no 'ß'" | Write "ss", or rephrase. Only ä ö ü Ä Ö Ü are available beyond plain ASCII |
| "translated in place: at most N characters" | That string must fit in the German string's space; shorten it |
| No pixel widths or preview | `GRAFIK/FONT_VGA.LBM` wasn't found in the original game folder |
| "The PNG is W×H; … is W×H" | The edited PNG must keep the original image size |
| An image looks wrong in the game | Use only colours from the image's own palette; colour 0 is transparent in sprites |

## 14. Package contents

| File | What it is |
|---|---|
| `erbe_studio.py` | The application |
| `translations.py` | The English translation (German → English). It is loaded at the first start, and it is the table format the [**Python engine**](https://github.com/havas79/das-erbe-python-engine) reads |
| `README.md` | The application manual |
