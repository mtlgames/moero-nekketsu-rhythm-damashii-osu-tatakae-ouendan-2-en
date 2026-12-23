# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 3. Identity build, not started. Phase 2 (debug tool) passed 2026-12-23: `python -X utf8 tools/debug/check.py`
  exits 0 (about 4 minutes with 10 emulators).
- **Done:**
  - Phase 0: repo, build, check, emulator. `tools/build.py` still writes the original image unchanged: it copies, it does
    not unpack and repack (that is phase 3).
  - Phase 1: `docs/re/` (files, text, graphics). The game has no script and no text engine: apart from the banner and six
    small Download Play files, all text is drawn. `script/graphics.tsv` lists 2,802 pictures with Japanese, transcribed, with
    the files that hold them. `tools/nitro.py` unpacks the ROM and draws every picture (needs `pip install lzallright`).
  - Earlier patches: three web searches found none, only an English menu guide
    (https://www.engadget.com/2007/05/18/english-guide-to-ouendan-2-menus/).
  - Phase 2: `tools/debug/` warps from a cold boot to 221 scenes (`scenes.tsv`), shows any of the 2,078 movie shots in the
    game's own player (`view.py`; this is the string viewer, all text is in pictures), and writes save files (`save.py`; a
    fresh one is byte-identical to the game's). How it works: `docs/re/screens.md`.
  - `script/textures.tsv`: real format and size of 119 of the 255 loose textures, logged from the game.
- **Not covered by the debug tool:** screen 0x3 never comes up; wireless screens run with made-up players, so the versus song
  list stays hidden; 136 textures were loaded by no scene (many belong to the play field, the other stages' result
  thumbnails and wireless play). Check those pictures in the files.
- **Next:** phase 3, unpack and repack the ROM byte for byte.
  - The first game's repo, `../osu-tatakae-ouendan-en`, has finished its phases 2-4 on the same engine: start from its
    `tools/ndsimage.py` and its identity test. Read and copy, never edit that repo.
- **Later phases, already known:**
  - Phase 3: LZ10 and BLZ encoders that reproduce the original exactly exist in the first game's `tools/ndsimage.py`. The LZO
    files (15,702 of them) are new here. If their encoder can't be matched, keep every untouched file's stored bytes and
    recompress only edited files; the game accepts `lzallright`'s output.
  - Phase 5: 2.6 MB are free at the end of the image, plus 6.5 MB of gaps between files.
  - Phase 6: rule once on the 応援 crests and the robot's 富1士 before any redraw (`docs/re/graphics.md`). Translate by text,
    not by picture: 2,165 texts for 2,802 rows. The first game shares characters and terms: compare its glossary.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocks.
  - Download Play children (tutorial and trial stage sent to another DS): left in Japanese for now, because an edited child
    will probably be refused by unmodified consoles (`docs/decisions.md` D9). Say so if you want them translated anyway.
  - Not tried by hand: keyboard input in the emulator window (scripted touch input works). To check: open
    `tools/desmume/desmume-qa/DeSmuME.exe`, load the ROM, touch the title with the mouse, press keys in a menu.
  - The dump's hash was not checked against No-Intro.
