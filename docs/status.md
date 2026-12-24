# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 7. Insert, fit, check: not started. Phase 6 is done: the whole game is in English and in the build.
  (Phase 5's check, `boxtour.py check`, reads shots in `work/qa/`, not in git: on a fresh clone run `boxtour.py` first.)
- **Done:**
  - Phase 0: repo, build, check, emulator.
  - Phase 1: `docs/re/` (files, text, graphics). The game has no script and no text engine: apart from the banner and six
    small Download Play files, all text is drawn. `script/graphics.tsv` lists 2,802 pictures with Japanese, transcribed, with
    the files that hold them. `tools/nitro.py` unpacks the ROM and draws every picture.
  - Earlier patches: three web searches found none, only an English menu guide
    (https://www.engadget.com/2007/05/18/english-guide-to-ouendan-2-menus/).
  - Phase 2: `tools/debug/` warps from a cold boot to 223 scenes (`scenes.tsv`), shows any of the 2,078 movie shots in the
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
  - Phase 5: English pictures go into the ROM through the build. `gfx/letters/*.tsv` says what to letter where
    (`tools/letter.py`; fonts: `docs/fonts.md`; one file per scene), `tools/insert.py` adds tiles and
    stops when a picture doesn't fit. The marker build shows every picture's number in the game, and `docs/boxes.tsv` has a
    measured box, a shot and the room for new tiles of all 2,730 pictures in use (36 of them by eye:
    `script/boxes_seen.tsv`). How it works: `docs/re/graphics.md`, "English pictures into the ROM".
  - Phase 6: `script/text.tsv` holds the Japanese and the English of all 2,699 pictures in use, `gfx/letters/<scene>.tsv` draws
    it. 161 pictures and 149 parts stay as drawn, each with its reason (`script/keep_jp.txt`, `script/keep_parts.tsv`): logos,
    crests, signs too small to read. Reviewers passed all 26 chapters of the story and every picture beside its original;
    `tools/offscreen.py` finds no text that runs off the screen. Verdicts are in `work/qa/`, not in git: on a fresh clone the
    two review tests are skipped.
- **Not covered by the debug tool:** screen 0x3 never comes up; wireless screens run with made-up players, and some of their
  dialogs and models were only seen by loading them in place of another file (SWAP); thumbnails of the parts on the result
  screen show only after a song that was really played (the `song_*` runs of `boxtour.py`).
- **Next (phase 7):**
  1. A check that the build changes nothing outside the files the lettering, `script/strings.tsv` and `gfx/places.tsv` name.
  2. `docs/polish.md`: add the reviewers' notes on pictures, lines `ok ... minor: ...` in `work/qa/pictures/verdicts/*.tsv` (about 1,600,
     many of pictures repaired since: only the last verdict of a picture counts). Fix or waive each group, tick it.
  3. Set the check in `docs/status.json`, then the full debug check on the English build.
- **How text is changed:** `tools/batches.py fix FILE --since none` for the script, the same words in `gfx/letters/`
  (`tools/reletter.py`), then `tools/preview.py check SCENE` and `tools/offscreen.py SCENE`. `tools/debug/oneshot.py` plays a
  shot in the game with only its own pictures lettered: it shows when each bubble comes up (decision D15, D16). Any change makes its verdicts stale: `tools/review.py pictures`
  reviews what changed (one at a time: they share `work/qa/pictures/chunks`), `tools/review.py story CHAPTER` the chapter, and
  the skill's `qa_gate.py verdict` records the chapter's report. The words of a shout stacked in rows (`sfx` styles) count as one.
  - The first game's repo, `../osu-tatakae-ouendan-en`, runs on the same engine: read and copy, never edit it.
  - 2.6 MB are free at the end of the image, plus 6 MB from packing files closer (`build.py` does it when needed).
- **This machine is shared:** several projects run emulators at once. With little memory free, `tools/debug/check.py` takes far
  longer than its 4 minutes and `test_identity.py` can stop with a `MemoryError`: run them one after the other.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocks.
  - Download Play children (tutorial and trial stage sent to another DS): left in Japanese for now, because an edited child
    will probably be refused by unmodified consoles (`docs/decisions.md` D9). Say so if you want them translated anyway.
  - Not tried by hand: keyboard input in the emulator window (scripted touch input works). To check: open
    `tools/desmume/desmume-qa/DeSmuME.exe`, load the ROM, touch the title with the mouse, press keys in a menu.
  - The dump's hash was not checked against No-Intro.
