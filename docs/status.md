# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon, not started. Phase 0 (setup) passed 2026-12-23: `python -X utf8 tools/setup_check.py` exits 0.
- **Done:** repo wired (build, check, pre-commit hook, guard), DeSmuME QA fork qa-5 and xdelta3 in `tools/`, emulator
  self-check passes on the original dump, boot route reaches the tutorial's first bubbles. `tools/build.py` still
  writes the original image unchanged: it copies, it does not unpack and repack (that is phase 3).
- **Next:** phase 1 (`docs/re/`: files, compression, text encoding, pointers, graphics-text survey). Known so far:
  - Header: title `OENDAN2`, code `AO2J`, version 0, 128 MiB, used size 0x7D6AF40, the rest 0xFF. ARM9 at 0x4000
    (0x586D0 bytes, RAM 0x02000000), ARM7 at 0x5C800 (RAM 0x02380000), 7 ARM9 overlays.
  - 20,724 files, nearly all under `data/`. Counts by extension: `NCGR_` 6488, `NSCR_` 5667, `NCLR_` 3206, `omv_` 2078,
    `NCER_` 982, `NANR_` 934, `oml_` 329, `ntfp_` 281, `ntft_` 255, `seq_` 173, `gui` 79, plus 3D models, 6 `sdat`,
    3 `srl` (nested ROMs, probably download play). Only 6 `txt` files, 312 bytes in all.
  - Guess, from those counts and the screenshots: most text (story bubbles, name cards, menus) is drawn as graphics, so
    the graphics-text survey is the main work.
  - The first game's repo, `../osu-tatakae-ouendan-en`, is being worked on at the same time and probably shares the
    formats (guess). Its `tools/nitro.py` unpacks `*_` files (LZ10 per its docstring) and renders NSCR/NCER/ntft to PNG.
    Read it, copy what is useful, never edit that repo.
  - Earlier patches: one web search found none for this game, only an English menu guide
    (https://www.engadget.com/2007/05/18/english-guide-to-ouendan-2-menus/). Romhacking sites not checked yet (D2).
  - The dump's hash was not checked against No-Intro.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocks. Not tried by hand: keyboard input in the emulator window (scripted touch
  input works). To check: open `tools/desmume/desmume-qa/DeSmuME.exe`, load the ROM, touch the title with the mouse,
  press keys in a menu.
