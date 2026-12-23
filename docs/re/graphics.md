# Graphics and the graphics-text survey

Nearly all of the game's text is here. Tools, in the order of the survey (each takes under a minute):
1. `tools/nitro.py unpack`, then `render` (every screen, sprite bank and texture to `work/gfx/survey/` with an `index.tsv`),
   `render --src work/nested/trial --out work/gfx/nested/trial` (and `tutorial`), and `models` (textures inside 3D models).
2. `tools/survey_groups.py`: one picture per group that differs only in its palette; pictures hidden by a black or wrong
   palette are drawn in false colours.
3. `tools/survey_sheets.py`: numbered contact sheets. Reviewers read them per `docs/graphics-survey-brief.md`.
4. `tools/survey_merge.py`: joins their tables with the file index into `script/graphics.tsv`.
5. `tools/survey_ocr.py`: a text detector over every picture nobody listed, to find missed ones (about 4 minutes).

## Inventory: `script/graphics.tsv`
One row per picture that shows Japanese: id, kind, every file that holds the same pixels, whether anything names those
files, the Japanese as drawn, notes for the redraw. This is the script of this project.

2,802 rows (2026-12-23): 1,131 bubbles, 721 sound effects, 534 labels, 369 signs, 23 system messages, 24 unclear; 2,165 different
texts, 27,786 Japanese characters. 71 rows are unused files, 15 belong only to the Download Play children (D9). That leaves
2,716 pictures in 2,730 files. Most of it is the story: 1,677 rows in the 16 stage folders, 299 in the bonus stages, 331 in versus.

How it was made: nine reviewers read 6,780 pictures on 90 sheets. Then a text detector ran over the 3,992 pictures nobody had
listed and flagged 355; looking at those found one miss (`s10/KNC_02_GD/bg1_s`). On pictures known to hold Japanese the
detector finds 98% of bubbles, 97% of labels, 57% of sound effects and 32% of signs. 24 random rows were compared with
their pictures: no misreading found.

What it does not guarantee:
- Bubbles and labels should be complete. A few sound effects and small signs may still be missing, and tiny ones may be
  misread; uncertain readings have a `?` or say so in the notes.
- The same Japanese is often drawn in several pictures (frames, difficulties): 2,165 texts for 2,802 rows. Translate by text.
- The robot of stage 13 wears 富1士 on its chest in about 45 rows: one ruling covers them all.
- Rank names differ in the original: `menu/rank_level` (unused) says 期待のホープ, the `rank_bg` plates 期待のルーキー.
- The 応援 crest on caps, armbands and skirts: listed only when bigger than about 24 px or beside other text. It is a costume
  mark, not a sentence: rule on it once before redrawing.
- `unclear` rows are marks that might be lettering. Look at them in motion in phase 8.
- `used` = `no` means that no movie script, code string or `.gui` layout names the file (`tools/loadable.py`). That is solid
  but not proven in the running game; `yes` can still be a file that is never shown.

## How a picture is put together
- **Screens** (verified: whole scenes render correctly): `NSCR` (map) + `NCGR` (8x8 tiles, 4 or 8 bpp) + `NCLR`.
- **Sprites** (verified the same way): `NCER` cells + `NCGR` + `NCLR`. Take the tile mapping from the **NCGR** (0 = 2D,
  0x10 / 0x100010 / 0x200010 = 1D 32K / 64K / 128K). The mapping field in many NCERs is junk (0x12FDE4).
- An `NCLR` with a `PMCP` chunk holds only some palette slots; the chunk lists which.
- **Textures** (`data/3d`): raw pixels with no header. Format and width are **guessed** by `render_texture()` from the colour
  count and from how alike neighbouring rows are. `script/textures.tsv` has the real ones for the 119 textures some debug
  scene loads, logged from the game's loader (`tools/debug/texlog.lua`, `textures.py`); three rows say `fits` = no (the
  file is not the size the format asks for). Of the 116 others, 12 had been guessed with the wrong size. The remaining 136 textures are still guesses. Use the table before redrawing a texture.
- **Model textures** (`.nsbmd`, TEX0 block): these do carry format, size and name; the palette is matched by name
  (verified by eye: faces, clothes and signs look right).
- Files that go together are named by the `.omv` scripts for movies, and by name elsewhere.

## Movie scripts (`.omv`)
Verified for the file names: rendering by these pairs draws the scenes unscrambled. The rest of the format is not decoded;
the first game's repo has notes on it. The first byte is a version: 8 (348 files) or 9 (1,730 files).
- Names are 24-byte NUL-padded fields with junk after the NUL: read up to the NUL only.
- Version 8 and all palette lists: `u32 count`, then `{u32 time, char name[24]}` per key. Other lists of version 9:
  `u32 count`, `{u32 time, u32 index}` per key (only the index's low 16 bits count), `u32 names`, then the names.
- A layer has a list of screens (`.NSCR`), then one byte and a list of tiles (`.NCGR`) for the same times. Before the layers
  come the palette lists, main screen first.
- Sprites: three names in a row: cells, tiles, palette. In four scripts junk has overwritten the NUL behind the tiles' name.
- Suffix `_m` = main engine, `_s` = sub engine. `~2`, `~3` in our picture ids = the same map with other tiles or palettes.
- Lines of a bubble often appear one after another as separate layers. Redraw all pieces of a scene together.

## The game draws these files
Verified by blanking two of them: `files.md`, Compression.

## Files nothing names
742 files, `python -X utf8 tools/loadable.py` lists them: about 60 loose names in `2d/`, `2d/menu/`, `3d/` and `3d/menu/`
(old buttons, the first game's song titles, placeholder faces) and the rest in movie folders. Don't redraw them unless the
marker tour (phase 5) or QA (phase 8) shows one on screen.
