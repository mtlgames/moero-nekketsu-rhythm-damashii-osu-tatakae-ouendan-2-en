# Reverse-engineering notes

One file per subsystem (text engine, pointers, compression, font, graphics). Mark every finding with how far it is
proven, so a later session doesn't build on a guess:

- **verified** - and how: a decoded known string, a corrupt-and-boot test, a breakpoint hit on the drawing path, a
  passing roundtrip test. Name the test or savestate.
- **guess** - and why it seems likely (byte pattern, another game, an earlier patch's notes). Promote it to verified
  before code depends on it.

Addresses are for the dump in `rom.sha1` unless a note says otherwise.

| File | Covers | State |
|---|---|---|
| `files.md` | layout, overlays, free space, compression (LZO, LZ10, BLZ) and its encoders, file types, Download Play children | verified by `tests/test_identity.py`, guesses marked |
| `text.md` | the few real strings (banner, Download Play titles), the font | verified by `tests/test_extract.py` |
| `graphics.md` | the graphics-text survey and inventory, picture formats, movie scripts, pictures to PNG and back | verified by `tests/test_extract.py`; 136 texture widths by eye |
| `screens.md` | screen numbers and manager, game state, save file, play lists and the movie player | verified by `tools/debug/check.py`, guesses marked |
