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
- One kind of map has one byte per entry, the tile alone: affine maps (five files `2d/menu/multi_loading_*`, one of them in
  the inventory).
- **Textures** (`data/3d`): raw pixels with no header. Format, width and palette file of all 255 are in
  `script/textures.tsv`, written by `tools/debug/textures.py`. Its `source` column: `loader` (119) = logged from the game's
  loader (verified; for `menu/dlg_msg04`, `dlg_msg05` and `tut_norm` the loader is told twice the height the file has),
  `look` (135) = no scene loaded it: format from the colour count, width by eye (text and pictures are unscrambled),
  `guess` = `red_a_s`, a pattern of black lines. Seen again at their real size, the nine textures the survey had drawn with
  a wrong width show no Japanese it had missed.
- **Model textures** (`.nsbmd`, TEX0 block): these do carry format, size and name; the palette is matched by name
  (verified by eye: faces, clothes and signs look right). The 11 inventory rows on characters are in format 5: 4x4 blocks
  of 2-bit pixels, each block with four colours of its own. The three signs and the flag on the map have 16 colours.
- Files that go together are named by the `.omv` scripts for movies, and by name elsewhere.

## Out of the ROM and back: `tools/gfx.py`
Verified by `tests/test_extract.py`: all 2,819 pictures of the 2,787 rows go through a PNG and back to the same bytes, with
all they show wiped first; maps, sprite attributes and palettes too. The other 15 rows are the Download Play children's (D9).
- `script/pictures.tsv` gives the files of every copy of a row's picture (rows can have up to 5 copies) and the other
  palettes the game draws it with (176 pictures): a redraw must look right in all of them. The PNG holds the game's colour
  numbers; the format is described at the top of `gfx.py`. Copies agree in every colour number, so one redraw fits all.
- `gfx.encode()` is the strict way back: same map, same tile count. `tools/insert.py` adds tiles (next section but one).
- 14 tile files serve several maps of the inventory: their pictures go in together. All maps per file: `script/users.tsv`.
- Every known palette hides 12 of the pictures (black or a fade): their PNG has a grey ramp.
- 46 of the files have a few tiles with ink that no picture shows: filler and scraps of scenery, no text
  (`script/unshown.tsv`, looked at 2026-12-23). The big one, `s09/KNC_04/dummy`, is a scrambled leftover that nothing names.

## Movie scripts (`.omv`)
Decoded to the last byte: `tools/omv.py` (layout at its top, from the game's reader 0x0205F524) reads all 2,078 shots without
a byte left over. The first byte is a version: 8 (348 files) or 9 (1,730 files). The names, as used before that:
- Names are 24-byte NUL-padded fields with junk after the NUL: read up to the NUL only.
- Version 8 and all palette lists: `u32 count`, then `{u32 time, char name[24]}` per key. Other lists of version 9:
  `u32 count`, `{u32 time, u32 index}` per key (only the index's low 16 bits count), `u32 names`, then the names.
- A layer has a list of screens (`.NSCR`), then one byte and a list of tiles (`.NCGR`) for the same times. Before the layers
  come the palette lists, main screen first.
- Sprites: three names in a row: cells, tiles, palette. In four scripts junk has overwritten the NUL behind the tiles' name.
- Suffix `_m` = main engine, `_s` = sub engine. `~2`, `~3` in our picture ids = the same map with other tiles or palettes.
- Lines of a bubble often appear one after another as separate layers. Redraw all pieces of a scene together.

## English pictures into the ROM
- **Lettering:** `gfx/letters/*.tsv` + `tools/letter.py` (operations at its top; fonts: `docs/fonts.md`) draw text over the
  Japanese PNGs. Hand-made PNGs win over it. `gfx/places.tsv` moves sprites that the game places one by one.
  `tools/tidy.py [--write] [ID..]` finds text that touches its bubble's outline and specks left in bubbles, and repairs
  them; `tools/changed.py` draws before/after sheets of pictures whose lettering changed since a git revision.
- **Cache:** `tools/kept.py` keeps lettered pictures, tile files and review pairs in `work/cache/`, named by a hash of all
  they are made from (tools, fonts, originals, lettering). It can be deleted at any time.
- **Insert:** `tools/insert.py` puts all edited pictures of a tile file in together, adds tiles up to the layer's room and
  stops with a reason if something doesn't fit. `tools/build.py` runs it. `script/users.tsv` lists every map that uses a
  tile file (2,714 of them), also maps outside the inventory; `FALSE_PAIRS` in `insert.py` are maps that fit by name only.
- **Room** (tiles a layer's file may hold; measured, `room N` in `docs/boxes.tsv`): sub screen background 0 512, 1-3 1,024;
  main screen 2 512, 3 1,024. A whole stage may grow by 100,000 bytes (`STAGE_ROOM`). Sprite memory peaks at 47 KB of
  128 KB (sub) and 16 KB (main), so sprites can grow; `tools/debug/objcheck.py SCENE` finds sprites that run into others.
- **Boxes:** `tools/marker.py` builds `build/marker.nds`, every picture filled with its number (3 hex digits) and block
  number. `tools/debug/boxtour.py` tours it and measures `docs/boxes.tsv`: 2,730 pictures, 36 of them by eye
  (`script/boxes_seen.tsv`). 87 pictures marked `no` in `graphics.tsv` are never loaded or never shown, and need no redraw.
- `tools/debug/torture.py` shows every character of the fonts in the game (last look 2026-12-24: all fine).
- Too small to read and can stay: the 応援 crests on caps and skirts of the 3D dancers, the two shop signs on the map.

## The game draws these files
Verified by blanking two of them: `files.md`, Compression.

## Files nothing names
742 files, `python -X utf8 tools/loadable.py` lists them: about 60 loose names in `2d/`, `2d/menu/`, `3d/` and `3d/menu/`
(old buttons, the first game's song titles, placeholder faces) and the rest in movie folders. The marker tour showed none of
them, so don't redraw them.
