# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

The same three as in the first game, copied from its repo on 2026-12-24. Source: https://github.com/google/fonts (`ofl/`),
downloaded 2026-12-23. `tools/letter.py` draws them with antialiasing.

| File | Licence | Redistributable in a patch | Used for (style in `letter.py`) | Changes made |
|---|---|---|---|---|
| fonts/Boogaloo-Regular.ttf | OFL 1.1 (Boogaloo-OFL.txt) | yes, as rendered glyphs | `bubble`: speech, captions, labels; legible from 11 px | - |
| fonts/MouseMemoirs-Regular.ttf | OFL 1.1 (MouseMemoirs-OFL.txt) | yes, as rendered glyphs | `narrow`: columns under about 45 px; from 14 px | - |
| fonts/Bangers-Regular.ttf | OFL 1.1 (Bangers-OFL.txt) | yes, as rendered glyphs | `sfx`: big sound effects; from 18 px | - |

Bangers has no small letters. "ij" touches in Mouse Memoirs at 14 px.
