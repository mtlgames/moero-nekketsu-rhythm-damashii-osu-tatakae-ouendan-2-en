# Skill gotchas

One line each: the skill reference file it belongs in, then the fact. The first game's repo has its own list, not repeated
here (`../osu-tatakae-ouendan-en/docs/skill-gotchas.md`).

- references/setup.md: `emu.py --selfcheck` with its defaults fails on a touch-only title. Press during the logos instead (Ouendan 2: `--mash-key t128,96 --frames 200`).
- references/setup.md: `emu.py` timed out with no frames (once at the default 300 s, twice at 40 s) while other projects' emulators filled the CPU; the same file passed in seconds later. Cause not proven, starvation at below-normal priority suspected. Pass a short `--timeout` and rerun before suspecting the ROM.
- references/setup.md: the GUI keyboard check can't be done unattended on Windows: a process started from a background shell doesn't get window focus, and forcing it would steal the user's.
- references/platform-nds.md (Compression): iNiS games can store a file as `1OZL`, u32 unpacked size, u32 packed size, raw LZO1X. `pip install lzallright` reads and writes it; the game accepts its output.
- references/platform-nds.md (Recon): Download Play children in `data/rom/*.srl` have no file system: look for `NARC` with `FE FF 00 01` behind it in the decompressed ARM9. Half the pictures in there have names the parent also has, but other pixels.
- references/graphics.md (Survey): `.nsbmd` models carry textures of their own (TEX0 block), which tile and screen renders never show. Here: a 押忍 balloon, shop signs and the squad's flag on the 3D stage map.
- references/graphics.md (Survey): a picture drawn with a wrong, nearly black palette can have many different colours, so counting colours doesn't find it. Compare brightness contrast as well.
- references/graphics.md (Survey): sort the pictures by height within a scene before packing contact sheets: 113 sheets became 90 for the same 6,780 pictures.
- references/graphics.md (Survey): whether a loose graphics file is used can be decided statically: turn the printf patterns in the ARM9 and overlays into regular expressions, and allow digits at the end, because code numbers a base name with `%s%d`.
- scripts/ocr_jp.py: on hand-drawn lettering its recognition step misses most of what is there. Measured on listed pictures: bubbles 20 of 67, signs 3 of 18, sound effects 0 of 32. The detector alone (`engine.text_detector(image)`) flagged 54 of 55 bubbles, 6 of 19 signs, 16 of 28 sound effects and 18% of clean pictures, five times faster. `engine(..., use_rec=False)` had no effect in the installed version. Run a control on known pictures before trusting a "0 found" (`tools/survey_ocr.py --control 270`).
- references/emulator-qa.md (Debug tool): a sister game built with another compiler shares almost no code bytes, so matching its code signatures found nothing. Search the disassembly for the strings and number tables both games use instead: that gave every address.
- references/emulator-qa.md (Debug tool): a warp can often leave the very first screen (here a headphone notice) instead of waiting for the title: 700 frames less in every cold boot.
- references/emulator-qa.md (Debug tool): under DeSmuME's JIT, `on_exec` on some function starts never fires (here the play-list opener), while others do. Hook a function deeper down (the file open) before deciding that code isn't reached.
- references/emulator-qa.md (Debug tool): wireless screens can be shown without a second console: let the host lobby create the link object, then keep writing "connected" and made-up players into RAM every frame.
- scripts/emu.py: its driver has globals of its own (`SHOTS` is a table). A `--var` or script global of the same name breaks one of the two: the error is "arithmetic on a table value".
- scripts/emu.py: `--route` wants a file; a route given as text fails with "bad argument #1 to 'lines'". `scene_states.py --sav-route` is the one that takes text.
