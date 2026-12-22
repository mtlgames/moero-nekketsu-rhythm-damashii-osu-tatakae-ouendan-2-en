# Skill gotchas

One line each: the skill reference file it belongs in, then the fact.

- references/setup.md: `emu.py --selfcheck` with its defaults fails on a touch-only title. Press during the logos instead (Ouendan 2: `--mash-key t128,96 --frames 200`).
- references/setup.md: the GUI keyboard check can't be done unattended on Windows: a process started from a background shell doesn't get window focus, and forcing it would steal the user's.
