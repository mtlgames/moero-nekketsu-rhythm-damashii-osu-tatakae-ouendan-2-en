# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 5. Engine spike and marker build, not started. Phase 4 (extract) passed 2026-12-24:
  `python -X utf8 -m pytest -q tests/test_extract.py` exits 0 (35 seconds).
- **Done:**
  - Phase 0: repo, build, check, emulator.
  - Phase 1: `docs/re/` (files, text, graphics). The game has no script and no text engine: apart from the banner and six
    small Download Play files, all text is drawn. `script/graphics.tsv` lists 2,802 pictures with Japanese, transcribed, with
    the files that hold them. `tools/nitro.py` unpacks the ROM and draws every picture.
  - Earlier patches: three web searches found none, only an English menu guide
    (https://www.engadget.com/2007/05/18/english-guide-to-ouendan-2-menus/).
  - Phase 2: `tools/debug/` warps from a cold boot to 221 scenes (`scenes.tsv`), shows any of the 2,078 movie shots in the
    game's own player (`view.py`; this is the string viewer, all text is in pictures), and writes save files (`save.py`; a
    fresh one is byte-identical to the game's). How it works: `docs/re/screens.md`.
  - `script/textures.tsv`: format, width and palette of all 255 loose textures (119 logged from the game, 135 by eye, 1
    guess).
  - Phase 3: `tools/ndsimage.py` rebuilds the image from decompressed files, overlays and ARM9; no edits give the original
    byte for byte, and `tools/build.py` goes through it. The BLZ and LZ10 encoders match the original's exactly. LZO
    (`pip install python-lzo`) matches for 14,666 of 15,702 files; the other 1,036 come out up to a few bytes longer with
    the same content, and the build keeps the stored bytes of any file whose content didn't change. An image with everything
    compressed again and packed closer passes the whole debug check (`docs/re/files.md`).
  - Phase 4: `tools/gfx.py extract` writes all 2,819 pictures of 2,787 inventory rows as indexed PNGs to `work/gfx/jp/`, and
    `gfx.encode()` turns them back into the same bytes (`docs/re/graphics.md`, last section). `script/pictures.tsv` lists
    the files of every copy. The 15 other rows are inside the Download Play children (D9). The 12 real strings (banner,
    Download Play titles) are in `script/strings.tsv` (`tools/romtext.py`). `tools/check.py` runs the test files in parallel.
- **Not covered by the debug tool:** screen 0x3 never comes up; wireless screens run with made-up players, so the versus song
  list stays hidden; 136 textures were loaded by no scene (many belong to the play field, the other stages' result
  thumbnails and wireless play). Check those pictures in the files.
- **Next:** phase 5: put redrawn PNGs and strings back through the build, choose the lettering fonts, build a marker ROM with
  every picture and string marked with its id, and measure a box for every text group (`boxes.py`).
  - The first game's repo, `../osu-tatakae-ouendan-en`, has finished its phases 3-5 on the same engine: start from its
    `insert.py`, `letter.py`, `marker.py` and `script/users.tsv`. Read and copy, never edit that repo.
  - `gfx.encode()` is strict: same map, same tile count. The insert step must be able to add tiles, put pictures that share
    a tile file in together (14 files), and find maps outside the inventory that use the same tiles.
  - 2.6 MB are free at the end of the image, plus 6 MB from packing files closer (`build.py` does it when needed).
- **Later phases, already known:**
  - Phase 6: rule once on the 応援 crests and the robot's 富1士 before any redraw (`docs/re/graphics.md`). Translate by text,
    not by picture: 2,165 texts for 2,802 rows. The first game shares characters and terms: compare its glossary.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocks.
  - Download Play children (tutorial and trial stage sent to another DS): left in Japanese for now, because an edited child
    will probably be refused by unmodified consoles (`docs/decisions.md` D9). Say so if you want them translated anyway.
  - Not tried by hand: keyboard input in the emulator window (scripted touch input works). To check: open
    `tools/desmume/desmume-qa/DeSmuME.exe`, load the ROM, touch the title with the mouse, press keys in a menu.
  - The dump's hash was not checked against No-Intro.
