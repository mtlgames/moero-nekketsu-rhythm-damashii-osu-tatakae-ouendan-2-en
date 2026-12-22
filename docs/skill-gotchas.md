# Skill gotchas

One line each: the skill reference file it belongs in, then the fact.

- references/setup.md: `emu.py --selfcheck` with its defaults fails on a touch-only title. Press during the logos instead (Ouendan 2: `--mash-key t128,96 --frames 200`).
- references/setup.md: `emu.py` timed out with no frames (once at the default 300 s, twice at 40 s) while other projects' emulators filled the CPU; the same file passed in seconds later. Cause not proven, starvation at below-normal priority suspected. Pass a short `--timeout` and rerun before suspecting the ROM.
- references/setup.md: the GUI keyboard check can't be done unattended on Windows: a process started from a background shell doesn't get window focus, and forcing it would steal the user's.
