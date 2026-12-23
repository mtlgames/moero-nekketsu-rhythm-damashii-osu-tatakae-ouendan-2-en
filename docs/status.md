# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool, not started. Phase 1 (recon) passed 2026-12-23: `python -X utf8 -m pytest -q tests/test_recon.py`
  exits 0.
- **Done:**
  - Phase 0: repo, build, check, emulator. `tools/build.py` still writes the original image unchanged: it copies, it does
    not unpack and repack (that is phase 3).
  - Phase 1: `docs/re/` (files, text, graphics). The game has no script and no text engine: apart from the banner and six
    small Download Play files, all text is drawn. `script/graphics.tsv` lists 2,802 pictures with Japanese, transcribed, with
    the files that hold them. `tools/nitro.py` unpacks the ROM and draws every picture (needs `pip install lzallright`).
  - Earlier patches: three web searches found none, only an English menu guide
    (https://www.engadget.com/2007/05/18/english-guide-to-ouendan-2-menus/).
- **Next:** phase 2, a warp to every screen, and a viewer for any movie shot.
  - The first game's repo, `../osu-tatakae-ouendan-en`, has finished its phases 2-4 on the same engine. Start from its
    `docs/re/screens.md` and `tools/debug/` (`warp.lua`, `view.py`, `save.py`, `check.py`, `scenes.tsv`). Read and copy, never
    edit that repo. Its addresses don't fit here: this game has 7 overlays in two RAM slots (`docs/re/files.md`), so a
    warp must also let the game load the right overlay.
  - Log the real texture formats and widths from the game's loader (its `texlog.lua`): ours are guesses.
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
