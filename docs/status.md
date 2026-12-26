# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 9. Release: passed; version 1.0 published 2026-12-26 (GitHub release `v1.0`), after the owner
  played the build and filed no reports.
  (Phase 5's check, `boxtour.py check`, and Phase 8's `tour.py check` read shots and verdicts in `work/qa/`, not in git.)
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
  - Phase 7: `docs/polish.md` groups the 1,364 small notes of the picture reviewers; each group is fixed or waived with a reason.
    `tools/tidy.py` moves text off its bubble's outline and removes specks; coloured outlines no longer turn grey at their edge.
    `tests/test_scope.py` checks that the build changes only the files the lettering, `script/strings.tsv` and `gfx/places.tsv`
    name, and leaves code, header and file names alone. `tools/kept.py` caches lettered pictures in `work/cache/`.
    The English build passed the whole debug check (223 scenes, 5 saves, 2,078 shots); a few pictures were touched up after it.
    After the outside review of the phase: no dialogue or caption is under 11 pixels any more (`script/small_text.tsv` lists the
    signs that are, a test fails on any other), the dots inside the menus' blue ring are gone, two swapped answers of stage 1
    are in speaking order, and healed art is cached under a hash of the tools too (an edit of `letter.py` redraws everything).
    After the second outside review: every shot was gone through for its reading order, 17 pictures changed (`docs/polish.md`), and
    `tools/order.py` tests it (`list SHOT` prints what stands together, in reading order; sentences cut without dots or a comma
    are only in that list). The picture reviewers, who see stills, now get the frame at which each text comes up. `order.py` and `tools/offscreen.py` now know where the sprites of the bottom screen stand.
  - Phase 8: `tools/tour.py` takes the build and the original through the same 393 runs (menus, wireless, stage flow, edited saves,
    whole songs) and puts them, with every movie shot, side by side on contact sheets for the review agent
    (`docs/visual-qa-brief.md`). `tools/shotcheck.py` compares each lettered picture with the screen: a text nobody can read whole
    fails, unless `script/hidden_ok.tsv` gives the reason. `tools/palaudit.py` compares the palettes with what the game loads.
    `tools/fresh.py` knows which runs and shots a new build changed, so only those are taken again. Fixed on the way: badges in
    wrong colours, texts hidden behind other art, off-centre buttons, name plates under the Back button, message strips that
    leaked into each other, the blinking dots on top of the words (`tools/dots.py`, D21).
    The review agent (`antigravity:gemini-4-neon-high`) reviewed all 1,529 sheets beside the original, with repair rounds
    fixing `preview/OS14_*` (`あと 2日` background calendar healed), `m03/KNC_05_AGD`, `s01/OP_03_04` (blank rejection slip
    and `REJECTED` edge), `s05/OP_05_06`, `s05/KNA_02_GD`, `s05/PLA_NL`, `s05/ED_03`, `s11/OP_01_02` (`Pensions`), `s11/PLC_NL`
    (`EEEEK!`), `s11/ED_05` (white `Tickets` sign), `s14/IN_01_e` (`Cheering` book cover), and `cmc/CM_01A_x` (`HERE WE GO!`
    spacing). `flow/play_OS07` settles to frame 1130 so `s07/IN_03_e/bg1_s` (5C3) is covered (`2,726/2,731` shown, 5 waived,
    0 failing). What stayed on purpose or was verified false positive (with evidence in `work/qa/verdicts/waived_phase8.tsv`):
    `map_3_*` (raw `s_00400`/`s_00560` identical geometry), `Score` colour reports (6x zoom cyan-blue matching JP),
    `preview_009`/`010` (shot-viewer leftover; clean in `card_OS05_002` and standalone `view.py`), `s01_019` (sequential bubbles
    at frames 0 and 45), `sb01_006` (original shake line), `OS13_good_001` (matches JP `ギリッ`), `s11_001`/`s11_028`/`s11_029`
    (`鬼` kept per D10), and `s05_003`/`s05_019`/`s05_024` (tight SFX boxes). `tools/tour.py check` exits 0.
- **Not covered by the debug tool:** screen 0x3 never comes up; wireless screens run with made-up players, and some of their
  dialogs and models were only seen by loading them in place of another file (SWAP); thumbnails of the parts on the result
  screen show only after a song that was really played (the `song_*` runs of `boxtour.py`).
  - Phase 9: `tools/release.py --version 1.0` passes and writes `release/Osu_Tatakae_Ouendan_2_EN_v1.0.zip` (xdelta patch and
    README; base SHA-1 `aaa518e8...`, patched `fb3a9ad4...`). Seven agent playtesters (start points:
    `tools/debug/playstart.py`) played all stages, the tutorial, menus and both endings: no blocker; every note is fixed or
    waived in `docs/bugs.md`. They found one Japanese screen left (the white "Saving..." of the finale), now lettered.
- **Next:** nothing in the plan; player reports come in as GitHub issues. After the release `tools/clean.py` removed
  `build/`, the emulator and most of `work/`: the fresh-clone line in `AGENTS.md` and a build bring them back. A later
  release needs the owner's word again.
- **Human QA:** the skill's `humanqa.py serve --orca` with `--play-arg=--hook=tools/debug/playlog.lua` and
  `--play-arg=--text-convert=tools/debug/playlog.py:convert`: a report then names the pictures loaded last.
  After any change: build, `view.py --stale`, `tour.py run|sheets|review|check`, then `release.py --version 1.0 --force`
  (or a new version number).
- **How text is changed:** `tools/batches.py fix FILE --since none` for the script, the same words in `gfx/letters/`
  (`tools/reletter.py`), then `tools/preview.py check SCENE`, `tools/offscreen.py SCENE` and `tools/order.py`. `tools/debug/oneshot.py` plays a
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
