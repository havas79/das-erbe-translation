# Das Erbe (1992) — Reverse Engineering Summary

## Overview

Das Erbe ("The Inheritance") is a 1992 German eco point-and-click adventure commissioned by the Umweltbundesamt (Federal Environment Agency), with the PC version co-funded by the State Government of Hesse. All of its text sits uncompressed in one Borland C++ executable, which made a full English translation possible without source code. The executable was later reverse engineered completely and its engine reimplemented in Python.

- **Credits (from the game):** PC version by Carsten Neubauer; Amiga original by Martin Wölk; graphics by Thilo Blochmann, Stefan Lindner and Thorsten Rauser, reworked by Jim Rankenberg.
- **Plot:** the player, nephew of the late architect Dr. Bruno von Bruch, inherits 3 million DM and Villa Bröckelstein in Stuttgart only if he renovates it without harming the climate or ozone layer. A secondary goal is winning over Lolita, the uncle's adopted daughter.
- **Archive:** 38 files, about 0.9 MB: one executable, one savegame and 36 images. The DOS version has no sound or music at all (no sound code, no sound files); only the Amiga version has music.
- **Delivered:**
    - an English DOS build (Das-Erbe_DOS_EN.zip) and the toolkit that produced it (Das-Erbe_translation_kit.zip);
    - a Python reimplementation of the engine (Das-Erbe_Python_Engine.zip, see *Python engine*);
    - an English title logo, "THE INHERITANCE", as PNGs and as a game-ready TITEL.LBM.
- **Tools used:** Python with the Capstone 16-bit disassembler for the translation work; Ghidra 11.3 (through PyGhidra) for the full decompilation, 312 functions with 4 switch tables recovered by hand; Pillow plus a custom IFF codec for images; DOSBox 0.74 under Xvfb for testing and speed measurements; Zig 0.13 to cross-compile the engine's music library.

## File inventory

The archive holds 38 files. All 36 images are 320×200 256-colour IFF PBM files (Deluxe Paint II "LBM"). File dates run from June to September 1992. "_O" files are overlay/sprite sheets that go with the base scene of the same name.

| File | Bytes | Role | German text in image |
|---|---|---|---|
| ERBE.EXE | 50,096 | Game program, all text, initial game state | (all game text) |
| ERBE.GAM | 6,162 | Savegame = data-segment snapshot DS:089C–20AD | — |
| TITEL.LBM | 25,978 | Title screen: "DAS ERBE" logo, house, UBA and Hesse logos | Logo (English version made separately) |
| ANWALT.LBM | 34,088 | Notary's office in Frankfurt | Wall certificate (illegible) |
| ANWALT_A.LBM | 23,850 | Notary face/mouth animation frames | — |
| HAUS.LBM / HAUS_O.LBM | 27,764 / 15,590 | Villa exterior / sprites (bike, car, bus-stop sign, junk) | — |
| WOHNZIMM.LBM / WOHNZI_O.LBM | 31,470 / 25,070 | Living room / furniture sprites, Lolita photo | — |
| KUECHE.LBM / KUECHE_O.LBM | 28,028 / 22,984 | Kitchen and stairs / fridge, oven, door sprites | — |
| KELLER.LBM / KELLER_O.LBM | 29,172 / 12,816 | Cellar with heater / heating-system sprites | — |
| COMPUTER.LBM / COMPUT_O.LBM | 35,114 / 36,446 | Attic room (PC, phone, bird) / bed, window, PC sprites | "Umwelt Bundes Amt" poster (kept) |
| GARTEN.LBM / GARTEN_O.LBM | 33,744 / 45,162 | Garden with compost / fire and sun-lounger animation | — |
| EINKAUF1.LBM / EINK1_O.LBM | 32,586 / 7,956 | Street 1: furniture shop, dry cleaner / door sprites | Posters translated; "MÖBEL GÖBEL", "-WASCH" kept |
| EINKAUF2.LBM / EINK2_O.LBM | 28,786 / 6,460 | Street 2: Inge's shop, launderette (also used as the launderette room) / door sprites | Shop sign and "Self-service" translated; "Wasch Salon", "Offen", "Ihre Nette" kept |
| IMBISS.LBM / IMBISS_O.LBM | 30,718 / 7,082 | Burger bar exterior / door sprites | Mostly English already; "Schnell Imbiss" kept |
| INGE.LBM / INGE_O.LBM | 24,892 / 10,492 | Inge's shop interior (fire extinguishers) / counter | "Tante Inge", "Emma" name tags (kept) |
| GOEBEL.LBM / GOEBEL_O.LBM | 30,210 / 6,720 | Furniture showroom / furniture sprites | "Möbel Göbel" name (kept) |
| AUTO.LBM | 17,496 | Traffic-jam ending (car, motorbike, clouds) | — |
| BUS.LBM | 11,048 | Bus animation frames | — |
| FAHRRADA.LBM | 20,636 | Hero cycling / undressing animation frames | — |
| HELD.LBM / HELD_S.LBM | 26,502 / 27,830 | Hero walk cycles / sweaty-shirt variant | — |
| OZON.LBM, OZON_A1.LBM, OZON_A2.LBM | 13,198 / 26,454 / 23,668 | Earth and ozone-hole ending animation | — |
| DISPLAY.LBM | 18,676 | User interface: verb icons, keypads, YES/NO, save panels | Translated |
| TELEBUCH.LBM | 5,436 | Phone-book page (4 tradesmen + numbers) | Translated |
| FONT_VGA.LBM | 16,036 | 8×8 proportional font, 128 glyphs | — |

ERBE.EXE also references ERBE.DAT, which is not in the archive. See the save-system section.

## ERBE.EXE internals

ERBE.EXE is an uncompressed, unpacked DOS MZ program built with Borland C++ 1991 ("Borland C++ - Copyright 1991 Borland Intl." at DS:0004). It uses the compact memory model: one near code segment, one data group (DGROUP), and a separate stack segment.

| MZ header field | Original | English build |
|---|---|---|
| File size | 50,096 bytes (98 pages) | 66,816 bytes |
| Header size | 32 paragraphs (0x200 bytes) | unchanged |
| Relocations | 6, all in segment 0, all to DGROUP 0x0677 | unchanged |
| Min. extra memory | 0x0179 paragraphs (BSS + initial stack) | 0x0008 |
| Initial SS:SP | 0x0D8C:0x0080 | 0x1031:0x0080 |
| Initial CS:IP | 0x0000:0x0000 | unchanged |

**Memory layout (load-relative):**

- **Code:** paragraph 0x0000, 0x6770 bytes (26,480). It is one segment (the game occupies CS:0000–54BE, the Borland runtime library starts at CS:5674), so every internal call is a near `call`.
- **DGROUP:** paragraph 0x0677 (file offset 0x6970). Initialised data runs DS:0000–5A3F (23,104 bytes); BSS runs DS:5A40–7144.
- **Stack:** originally its own segment at DGROUP+0x7150. The far heap starts right after the stack.

**Startup (C0 at CS:0000):**

1. Loads DGROUP into DS from a relocated `mov dx,0677h`.
2. Reads `_stklen` from DS:59DC (minimum 0x200).
3. Shrinks the memory block with INT 21h/4Ah to SS + stack size.
4. Moves SP, then zeroes BSS from DS:5A40 to DS:7144.
5. Calls `main` at CS:54BF.

The startup code reads SS at run time and never hard-codes it. That is what made it safe to move the stack segment.

**Main loop (CS:54BF):** title screen, interface set-up, then the start menu (NEW / LOAD). After that, room after room: `enter_room` (CS:455D) draws the room, and the room's scene routine from the scene table runs until it returns the next room. Room 0x11 ends the game (game over or won) and goes back to the start menu; 0x12 (Esc) quits.

| Scene routine | Rooms | Purpose |
|---|---|---|
| CS:4827 | 1 | Notary reads the will (talking head), then room 3 |
| CS:4839 | 2 | Notary pays out; with all four Lolita tasks done, scene 6, otherwise the end |
| CS:4C83 | 3–5, 7–15 | Normal room: verb/object command loop |
| CS:4861 | 6 | Lolita ending in the garden |
| CS:490C | 16 | Traffic-jam ending (using the car) |

## Data segment map

All game text, the object and room tables, and the run-time buffers live in DGROUP. Offsets below are DS-relative; add 0x6970 for the file offset in the original EXE.

| DS range | Contents |
|---|---|
| 0004–4E | Borland copyright, "Divide error / Abnormal program termination" |
| 0092–0181 | Hero animation frame table (direction × 12, bit 7 = mirrored), then frame source x / y / width tables at 00F2 / 0122 / 0152 |
| 0183–185 | Flags: ticker busy, game-over type (0x184 / 0x185) |
| 0186–0205 | 16×8 mouse cursor, column by column |
| 0206–209 | Far pointer to the pending game-over message |
| 020A–4B8 | 38 file names (`grafik\*.lbm`, `erbe.gam`, `erbe.dat`) |
| 04B9–548 | 13 verb/UI strings, each with a trailing space ("Untersuche ", "mit ", "Ja "…) |
| 0549–560 | Empty names and digit names "0"–"9" (keypad buttons) |
| 0561–826 | 74 object names, alphabetical ("Aquarium " … "Zigarette ", "Nix ") |
| 089C–20AD | **Saved game state**, 6,162 bytes, identical to ERBE.GAM |
| 089C + 6·n | Object states, 6 bytes each: +0 kind (1 = door that exits when open, state 0x80; 2 = vehicle that exits when used), +2 state (5 = gone), +4 the object it combines with |
| 0AFA + 32·n | 165 object/button records, 0x20 bytes each (0AFA–1F99): +0 object id, +2 show mask (sprite drawn when state & mask; 5 = hidden, 9 = not clickable), +4/+6 sprite source x/y, +8/+A width/height, +C/+E screen x/y, +10 name pointer, +12–18 exit (room, hero x, y, facing), +1A–1E walk-to point and facing |
| 1F9A + 14·n | Room table, rooms 0–16, 0x0E bytes each: background LBM, overlay LBM, entry-text pointer, first record, record count, walk-floor pointer, hero-visible flag, horizon |
| 2088–20AC | Game variables: room, eco-damage (game over at 5), renovation task bits, Lolita bits, hero x/y/animation/direction, hero visible, sweaty-shirt flag, won flag, inventory scroll position, 16 inventory flags, horizon |
| 20AE–20CF | Scene table: one routine per room (see *Main loop*) |
| 20D0 + 16·n | Verb handler table: 8 near pointers per record (examine, take, use, open/close, read, sit, buy, go to). Not part of the saved state. |
| 2B20–2B2B | Ticker state: column countdown, current char, far text pointer, queued pointer, scroll position |
| 2B38–2B47 | " : " prompt, then a 13-byte keypad input buffer at 2B3B |
| 2B48–57B5 | 228 messages: descriptions, dialogue, BTX menus, notary speech, endings, credits |
| 559D–55BF | Puzzle codes "007", "690815", "42031", "57512", "60700", "66381" |
| 55C0–561B | Notary mouth-animation sequence (92 bytes) |
| 5624–564B | Traffic-jam cloud sprites, walk steps (−2/+2/−1/+1) |
| 59DC | `_stklen` |
| 5A40–7144 | BSS: screen buffers, walk-floor table 5A74 (320 words), ticker strip 6008–6967, mouse x 6970 / y 6006, glyph widths 6C84, glyph bitmaps 6D04 (128 × 8 bytes) |

The object records fall into four groups: 0–13 start/save panel buttons and keypad, 14–29 the 16 inventory items, 30–52 the 23 interface buttons (verbs, with, yes, no, back, OK, scroll arrows, six inventory lines), and 53–164 the room objects.

Four rooms have entry text: the cellar ("Hier unten ist es ziemlich kühl!"), the attic (the heat warning), Goebel's showroom (the welcome speech) and Inge's shop (the slogan).

Nine message strings have no pointer anywhere in code or data. They are either unused or reached by pointer arithmetic, so they were translated in place.

## Key routines

The engine uses VGA Mode X (unchained 320×200 with plane writes through port 3C4h) with three pages: visible, draw and background. It is driven by one per-frame update at CS:155E, which saves the area under the mouse cursor, draws the cursor, flips pages, restores the cursor area and reads the mouse. Text strings are always passed as far pointers (`push ds / mov ax,offset / push ax`, bytes `1E B8 xx xx 50`). That pattern made every text reference easy to find.

| Address | Routine | Notes |
|---|---|---|
| 022F | Wait for vertical retrace | Port 3DAh bit 3; the game's only timer (see *Timing*) |
| 02D7 / 02F2 / 0341 | Set palette, fade in, fade out | The palette of the last decoded image becomes the current one |
| 04A4 | Restore rectangle | From the background page, in whole 4-pixel groups |
| 052D | Page flip | CRTC start address, then the retrace wait |
| 0578 / 0637 | Blit opaque / transparent | Colour 0 transparent, clipped |
| 0776 | Scaled, mirrored sprite blit | Two 16-bit error accumulators; does not clip at the screen edge |
| 0B5C | Font loader | Reads FONT_VGA as a 40×4 grid of 8×8 cells; colour 7 = ink. Builds glyph bitmaps at DS:6D04 and widths at DS:6C84. Space is forced to 7 px. |
| 0C3C | Draw character | Index = char − 0x20 (0x20–0x9F, umlauts at 0x81/84/8E/94/99/9A); advance = width + 1 |
| 0CF3 | Image decoder | IFF PBM, ByteRun1 |
| 0FD5 | Ticker: queue message | Stores a far text pointer at 2B22, or queues it at 2B26 if one is running |
| 104A | Ticker: step one column | Shifts the 300-column strip at DS:6008 left and paints it at x=11, y=131. Text never wraps. |
| 1592 / 15F9 / 160D | Fill rect, set cursor, newline (+8 px) | Fill rect is inclusive; x=320 runs into the next line |
| 161D | Pixel width of string | Sum of glyph widths + 1 |
| 1657 | Print string at cursor | \n and \r start a new line at the starting x. Used by the title screen, BTX and prompts. |
| 16E5 / 1761 | Load / save file | Opens with mode 8001h, chunks of 32 KB |
| 17F2 | Poll input | INT 16h keyboard. A new left click returns 0x0D (Return); a right click returns 0x20. |
| 18EC / 1917 | Mouse init / read | INT 33h. Range x 0–319, y 0–192. Arrow keys move an 8-px cursor when there is no mouse. |
| 1A71 | Show message | Ticker with wait = pixel width + 300 steps; any input skips it |
| 1ABC | Yes/No question | Ticker, then "Bitte Ja oder Nein anklicken!" centred at y=131; returns 1 for Yes |
| 2344 | Compare keypad code | Against the 6 puzzle codes |
| 2383 / 24C9 / 25EA | Start menu / save panel / keypad | Start menu loads ERBE.DAT or ERBE.GAM into DS:089C; the save panel writes ERBE.GAM |
| 3203 | BTX screen | Up to 5 lines at 0,0 on a 320×128 panel |
| 414A / 416D / 4190 | Queue game over | Three ending types (plain, heat/CO2, ozone/CFC) |
| 438A / 445B | Draw hero / draw scene | Hero scale = horizon − (128 − y), in 1/128; drawn before the first object whose bottom is below the hero's feet |
| 455D | Enter room | Unpacks the walk floor, loads the room's images (skips a 0 pointer), draws the scene |
| 4762 | Notary speech | Loops mouth frames from DS:55C0 until the ticker is empty |
| 4A51 | Hit test | Walks the 0x20-byte records in order; first match wins; skips show mask 5 and 9 and state 5 |
| 4B2E / 4B73 | Can stand / walk to | ±2 px horizontally, then ±1 px vertically; the floor is a minimum y per column, checked over 39 columns |
| 4C83 | Room command loop | Verb, object, [with, object], OK; then walk there and call the handler |
| 52DD | Title sequence | TITEL.LBM, then 5 credit pages at x=80, y=155 (max 5 lines, ~240 px) |
| 54BF | main | See *Main loop* |

There is no line wrapping anywhere. Most text appears on the one-line scrolling ticker, so message length is effectively unlimited. Only the title credits, the command line (~300 px), the BTX menus and the centred prompts are width-limited.

## Timing

The game has no timer of its own: no PIT programming, and the BIOS clock (INT 1Ah) is read once at start-up. Its only pacing is the wait for the next vertical retrace at CS:022F, called once per frame from the page flip and directly in a few cut-scene pauses. The VGA refreshes this mode at 70.086 Hz, so the game runs at 70 fps on a fast PC and slower when a frame's drawing misses the retrace.

Measured in DOSBox 0.74 with the original EXE:

| DOSBox cycles | Message scrolling | Walking | Door → next room |
|---|---|---|---|
| 2000 | 70 fps | 21 fps | — |
| 3000 (DOSBox default) | 70 fps | 28 fps | 0.75 s |
| 6000 | 70 fps | 42 fps | 0.38 s |
| 8000 | 70 fps | 53 fps | — |
| 10000 and above | 70 fps | 70 fps | 0.22 s (20000: 0.11 s) |

The Python engine reproduces this by counting the instructions of each drawing loop and of image decoding, and fitting frame time to these measurements (within about 1 fps).

## Save system

A saved game is a raw 6,162-byte (0x1812) dump of DS:089C–20AD. The shipped ERBE.GAM is byte-identical to the EXE's own initial data, so it is effectively a "fresh start" save.

- **NEU / NEW:** tries to load ERBE.DAT, which does not ship and is never written (`main` saves it with size 0). The load fails silently, and the game starts from whatever state is in memory: the built-in one on first start, the broken one after a game over.
- **ALT / LOAD:** loads ERBE.GAM.
- **Disk icon → SAVE:** writes ERBE.GAM. The message "Zum Speichern Schreibschutz entfernen!" ("Remove write-protect to save!") shows when the write fails.
- **Not saved:** everything outside DS:089C–20AD, including the verb handler table at DS:20D0. The game changes that table once at run time (the attic door), which causes the attic soft lock listed under *Bugs in the original*.
- **Consequence for translation:** the saved block contains the object-name pointers and room-text pointers. Both ERBE.EXE and ERBE.GAM therefore had to be patched.
- **Compatibility:** the English build leaves all German strings at their original offsets. Saves from the German version still load; their object names display in German, and everything else is English.

## Graphics assets

Every image is an IFF `FORM PBM` (chunky 8-bit) file of 320×200 pixels with ByteRun1 compression. The chunks are BMHD, CMAP (256 × RGB), DPPS, 16 CRNG colour-cycling ranges, a TINY thumbnail, and BODY. The game reads BMHD, CMAP and BODY. Scene backgrounds use the top 128 lines; the bottom area holds the interface.

**Image roles:**

- **Scenes:** HAUS, WOHNZIMM, KUECHE, KELLER, COMPUTER, GARTEN, EINKAUF1, EINKAUF2, IMBISS, INGE, GOEBEL, ANWALT. The launderette (room 15) has no image of its own: it is the EINKAUF2 street seen up close, and relies on the street's images still being in memory.
- **Sprite sheets:** the matching `_O` files, plus HELD and HELD_S (hero) and FAHRRADA (bicycle).
- **Cut-scenes:** BUS, AUTO (traffic-jam ending), OZON / OZON_A1 / OZON_A2 (ozone-hole ending), ANWALT_A (notary's talking face).
- **UI and system:** DISPLAY, TELEBUCH, FONT_VGA, TITEL.

**Font (FONT_VGA.LBM):** 128 cells of 8×8 in a 40-column grid; pixel colour 7 = set. Glyphs cover ASCII 0x20–0x7E plus ü ä Ä ö Ö Ü at their CP437 codes, but not ß. Uppercase glyphs are 7 px wide, lowercase 2–7 px. The English translation uses only ASCII.

**Interface (DISPLAY.LBM):** the top panel holds 10 verb icons in two rows (examine, use, open/close, go to, read; take, write, buy, sit, save). Below them are "with", JA, NEIN, back and OK, and the scroll arrows. The lower area holds sprites copied in at run time: the 12-key keypad, the start panel, the save panel and inventory frames.

**German text baked into images, and what was done:**

| Image | Original | English build |
|---|---|---|
| DISPLAY | JA / NEIN (red embossed) | YES / NO |
| DISPLAY | SPIELSTAND, NEU, ALT, FEHLER (load panel) | START GAME, NEW, LOAD, ERROR |
| DISPLAY | SPIELSTAND, FEHLER (save panel) | SAVE GAME, ERROR |
| TELEBUCH | Klimatechnik Huber, Malermeister Braun, Abfalldienst Rens, Installateur Waldmann | Huber Climate Tech, Braun Painters, Rens Waste Disposal, Waldmann Plumbing |
| EINKAUF1 | NICHTS IST SO FEIN WIE CHEMISCH REIN! | NOTHING BEATS DRY CLEANING! |
| EINKAUF1 | ALLES WIRD WIEDER SAUBER | ALL GETS CLEAN AGAIN |
| EINKAUF2 | INGES LEBENSMITTEL UND METZGEREI | INGE'S GROCERY AND BUTCHER |
| EINKAUF2 | Selbstbedienung | SELF-SERVICE |
| TITEL | "DAS ERBE" neon logo | Kept in the release; an English "THE INHERITANCE" logo was drawn separately (below) |
| COMPUTER, TITEL | Umwelt Bundes Amt | kept (agency name) |
| EINKAUF1 / GOEBEL | MÖBEL GÖBEL, -WASCH | kept |
| EINKAUF2 | Wasch Salon (script), Offen (tilted), Ihre Nette | kept |
| INGE / INGE_O | Tante Inge, Emma name tags | kept |
| IMBISS | Schnell Imbiss (tiny poster) | kept |

Replaced text was redrawn in the local style. Red labels got grey emboss highlights. The phone book uses the game font emboldened. The posters and signs use hand-made 4×6 and 5×7 pixel fonts in the original ink and background colours.

**English title logo:** the neon logo uses its own palette ramp (indices 192–215 for the glow, 1 for the white tube, 0 for the drop shadow), so it could be removed cleanly and the night sky filled back in from its surroundings. "THE INHERITANCE" was then drawn as smooth hand-bent neon strokes in the same colours, slant and shadow, and written back into a TITEL.LBM that decodes pixel for pixel to the new picture. It is delivered separately (Das_Erbe_title_EN_v3 PNGs and TITEL.LBM); copying it into `GRAFIK/` replaces the German logo with no other change.

## Text inventory and translation

The EXE holds 315 translatable strings: 11,829 bytes of German, which became 10,791 bytes of English. Eight more strings are data and stay as they are: the " : " prompt, the six keypad codes and "HG#".

| Group | Strings | Shown via | Width limit |
|---|---|---|---|
| Verbs and UI words | 13 | Command line ("Use X with Y") | ~300 px for verb + object + "with" + object |
| Object names | 74 | Command line, inventory list | Same as above |
| Descriptions and reactions | ~160 | Ticker | None |
| Phone dialogues (Lolita, Huber, Braun, Rens, Waldmann) | 19 | Ticker + Yes/No | None |
| BTX videotex menus | 21 | Fixed screen, 5 lines | 320 px; longest is 185 px |
| Game-over lessons | 22 | Ticker | None |
| Notary speeches, endings | 4 | Ticker with talking head | None |
| Title credits | 5 pages | Fixed text at x=80 | ~240 px, 5 lines; longest is 193 px |

**Puzzle data found in the text:**

- **Bicycle lock combination:** 007, on a note on the attic pinboard.
- **Lolita's number:** 690815, written on the back of her photo.
- **Tradesmen's numbers, from the phone book:** heating firm 42031, painter 57512, waste disposal 60700, plumber 66381.
- **Winning conditions:** renovate with eco-friendly choices; you get the environmental certificate only once the house is fully in order (task bits 0x1FFE). Wrong choices trigger one of 22 educational game-overs, about CFCs, halons, tropical wood, short-haul flights, oil heating and so on; 5 eco-damage points end the game.

**Translation choices:**

- **Names:** "Villa Bröckelstein" became "Villa Crumblestone"; DM prices stay as they are.
- **Puns and slogans:** adapted rather than translated literally, e.g. "Ohne Moos nix los" → "No dough, no go" and Inge's Uhu-glue parody → "Whatever the case, Inge's got it in place."
- **Wording rules:** English uses ASCII only, so names like Wölk became Woelk. Trailing spaces on verbs and names are preserved, because the command line joins them.
- **Full table:** every string pair is in `translations.py` in the toolkit (and in the Python engine).

## Bugs in the original

Found during the reverse engineering and while testing the Python engine. "Fixed" means fixed in the Python engine; the English DOS build keeps the original behaviour.

| Bug | Cause | Python engine |
|---|---|---|
| Attic door stops working after loading a game saved with the radiator off | The radiator (CS:2ED5) and bird (CS:3D45) routines clear the door's *go to* handler at DS:283E, which lies outside the saved range; after loading, CS:3D45 is back, does nothing, and blocks the exit | Fixed: the slot is rebuilt from the saved radiator and bird states on every load |
| Launderette shows garbled graphics in wrong colours after loading a game saved inside | Room 15 has no images and relies on the street's still being in memory; after LOAD the buffers hold the start-menu panel | Fixed: the street images are loaded when they are missing |
| Brochure reappears in the launderette window after it was taken | It exists as two records (132 in the street, 162 inside) sharing one object; taking hides only record 162 | Fixed: both are hidden; old saves repaired on load |
| The certificate man can be clicked before he appears | `hit_test` (CS:4A51) does not check the state bit that makes him visible | Fixed: not selectable until he appears |
| Hero sprite spills past the right edge for a frame or two while walking to the launderette door (walking poses reach x=326; a few shoe pixels, confirmed in DOSBox) | The scaled blit CS:0776 does not clip; Mode X addresses wrap to the next line's left edge | Clipped |
| NEW after a game over restarts from the broken state | ERBE.DAT is never shipped or written | Falls back to the built-in initial state |
| BTX flight booking can never trigger its game over | The key is compared with 2 instead of '2' | Kept |
| BTX railway menu accepts any key as a booking | No check on the key | Kept |
| The *Write* verb never does anything | No handler slot for it; letters are written by using the pen with the paper | Kept (answers "That won't work.") |
| Without a train booking, the certificate man asks "fly to Frankfurt?": *yes* does nothing, *no* wins | CS:3D04 returns on *yes* and only continues on *no* | Kept |

## Patch, testing and limitations

The English build appends a 10,807-byte string block to DGROUP at DS:7150, after BSS. All 379 pointers to German text are redirected to it, and nothing else in the program moves.

**How the patch works (****`patch.py`****):**

1. **Code pointers:** 237 found: 235 by scanning code for `1E B8 imm16` (push ds; mov ax,offset). The other 2 are `C7 06 CA 12 imm16`, which swap the car/garage object name. Jump targets that happened to match string offsets were excluded.
2. **Data pointers:** 142 found. They are the name fields (+0x10) of the 0x20-byte object records and the entry-text fields of the room table, patched in both ERBE.EXE and ERBE.GAM.
3. **In-place strings:** the 9 strings with no pointer were overwritten in place with shorter English. "What do you want to do with that?" was cut to "What will you do with it?" to fit.
4. **File and header changes:** the load image was extended with zeros through BSS, then the new block. In the MZ header, SS moved from 0x0D8C to 0x1031, minimum allocation dropped to 8 paragraphs, and the file size fields were updated. The startup code adapts because it reads SS at run time.
5. **Graphics (****`gfx.py`****):** images were re-encoded with a ByteRun1 encoder that keeps all original chunks. Each output was checked to decode pixel-for-pixel to the edited image.

**Tested in DOSBox 0.74 (S3 SVGA, 20,000 cycles) under Xvfb, driven with xdotool:**

- [x] Title and credits
- [x] NEW game and the notary's opening speech
- [x] Examine, Read, Open, Go to and the command line
- [x] Room entry text
- [x] Living room, kitchen and attic
- [x] A full phone call with Yes/No prompts
- [x] Saving to ERBE.GAM (new pointers confirmed in the file)
- [ ] BTX screens, the shopping streets and the endings in DOSBox itself. The whole English text, including these, was played through to the best ending in the Python engine, which runs the same data.

**Practical notes:**

- **DOSBox mouse:** game y runs 0–192, so a click lands about 12 px above the visible pointer under some host scaling. Clicking slightly low on keypad buttons helps.
- **German saves:** they still load, with German object names.
- **Logo and proper names:** the proper names painted on buildings remain German by design; the English logo is a separate, optional file.
