# Lettering brief: Osu! Tatakae! Ouendan 2 (Nintendo DS)

You replace the drawn Japanese of whole scenes with English, for a fan patch. The English is final text in
`script/text.tsv` (columns `id scene shot jp en`); you decide where and how it is drawn, and write one line per step in
`gfx/letters/<scene>.tsv`. `tools/letter.py` draws the lines. Do the work yourself; no subagents.

## Read first
1. The top of `tools/letter.py` (lines 1-40): the operations and styles. That is the whole language.
2. Examples from the first game, same tool: `../osu-tatakae-ouendan-en/gfx/letters/s06.tsv` (read only; 200 lines at a time), and
   the lines already in `gfx/letters/s01.tsv`.

## Files
Write only `gfx/letters/<scene>.tsv` of your scenes (header `id	op	where	style	text`, 5 tab-separated columns, `-` for an
unused style or text) and `work/preview/`. Other agents are writing other scenes at the same moment: don't touch their
files, `tools/`, `script/` or `docs/`, and don't commit. Keep lines that are there already unless they look wrong.
Write the file with the Write/Edit tool, or append rows with `printf`; heredocs holding backslashes and `sed -i` are blocked. A
small generator script in `work/preview/` is fine for families of pictures (the same line on easy, normal, hard, extra).
If a file is longer than ~4 KB, Read returns only a stub: read it with offset and limit (200 lines at a time works).

## Per scene
1. `python -X utf8 tools/preview.py show SCENE` writes `work/preview/SCENE/show_NN.png` (Japanese with coordinate rulers)
   and `list.tsv` (id, kind, English, how much of the picture is visible in the game; for sprites each cell's box, its
   place in the PNG, and where the shots put it). Look at every sheet. **Coordinates: read them off the yellow rulers**,
   not off the sheet's own pixels; a tick is 8 pixels, a number every 16.
2. Write the lines, then `show` again (Japanese and English side by side) and fix. `show SCENE --left` = only pictures
   without lines. `show ID ID` works too (output in `work/preview/<scene>_ids/`).
3. `python -X utf8 tools/preview.py game SCENE` plays the scene's shots in the emulator (a few minutes; run at most one
   at a time, once near the end and once after fixes; the machine is shared) and writes `game_NN.png`, original | English per
   moment. Look at all of them: text cut off at the screen edge, hidden behind another picture, shown before its bubble, or
   colliding with a sprite is only visible here.
4. `python -X utf8 tools/preview.py check SCENE` must end with "all lettered, everything fits". It compares your text with
   the script word by word (line breaks and the order of the parts are free).
5. `python -X utf8 tools/offscreen.py SCENE` names English that runs off the screen in the movie: move or shrink it.

## How it should look
- Horizontal English, everywhere. A comic lettered by a professional: nothing of the Japanese left, art untouched.
- **Bubbles:** `clear` the Japanese column(s) (or `fill` with the bubble's white), then `text` in the largest box that
  stays inside the outline; style `bubble` with `o` for round bubbles. Wipe ALL columns, to the last stroke and dot, but keep the
  wipe inside the outline: several narrow boxes follow a spiky bubble better than one big one. Prefer 12-14 px; 11 is the floor,
  `narrow` 14+ for thin bubbles. Text may break anywhere between words, never inside one; `\n` forces a break.
- **A thin vertical caption or sign** can't hold English: heal it away and put the caption as a wider plate (`fill
  #ffffff/#000000`, or the colours of the original plate) or outlined text over a quiet part of the same panel, on
  neither a face nor another text. Keep the same place on a sheet that is assembled from pieces.
- **Sound effects:** `sfx` with the colours, gradient, outline and tilt of the original, about as large as the original and in its
  place; effects under 18 px use `bubble` with an outline. A big effect hides its own repair.
- **Healing art:** name the colours of the lettering and its rim, grown a little: `#000000/#ffffff+1@patch` (`+2` when a halo stays)
  rebuilds drawn art; `@smooth` for gradients and soft shading; `@tb`/`@lr` along stripes; `@x,y` along speed lines that meet at that
  point; `copy` for patterns; `fill` for flat colour; `poly` to redraw an outline. `*` only on small or plain areas. If the
  lettering's black also is the art's outline, use small rectangles around each letter. Repairs first, text last. Look at the
  result: no smears, no black blocks. A hole that can't be repaired goes under the English.
- **Few lines:** 2 to 15 per picture, a hard one 30. Never paint art pixel by pixel or run by run with generated `fill`s (that copies the
  game's art into the repo, and nobody can edit it): one `heal`, `copy` or `rows` over the area, small flaws under the English are fine.
- **Transparent layers:** many effects and captions lie alone on a transparent picture: `fill rect -` wipes them.
- **Sprites (`.cells`):** each cell is a separate picture that the game places and shows on its own, often one line of a
  bubble at a time. Keep every part of the English on the cell of its Japanese part, so that it appears at the right
  moment. The ` | ` parts of `jp` and `en` match one to one. A cell too narrow for its English: `cell` gives it a new,
  larger box (see letter.py; the line in `s01.tsv` for `OP_01_02/obj_s` is an example; boxes from `list.tsv`).
  A new sprite may stand up to the screen edge (256x192), not past it.
  When one bubble's lines are spread over cells of the same moment, spread the English over them.
- A line the game spells one sprite at a time from right to left: report `MOVE	shot	sprite	what`, the controller moves the sprites.
- **Reading order:** English is read left to right, top to bottom. Two captions of one speaker or one sentence that stand side by side
  at the same moment change places (or are stacked). Bubbles of two speakers stay.
  When the two are separate pictures, letter them swapped and report one `SHORTER` line for each with its new English.
- ` | ` separates texts apart in the picture; `~` as a part means that part stays as drawn.
- The same picture often exists several times (`bg1_s`, `bg1_sb`, `_e _n _h _x`, a grey or flashing copy): letter them identically.
- Text partly outside the visible box of `list.tsv` ("shows") is cut off in the game.

## When it doesn't work
- The English is too long even at the smallest size with a moved or widened box: draw the shortest wording that keeps the
  meaning and report it as `SHORTER	id	the new full en column`. Never drop a part, never abbreviate names.
- The Japanese is so small (under ~6 px) that English there would be a smear, or it is a crest or emblem: leave it, report
  `KEEP	id	reason`. If only one part is so: `SHORTER` with `~` for that part.
- The Japanese in the picture says something else than `jp`: report `TEXT	id	what you see`.
- A tool fails on you: report it, don't change it.

## Repairs after a picture review
Your prompt names a findings file: `id  issue  what and where` (coordinates `x,y` in the picture, from a reviewer who compared
original and English). The words are final; only their lettering changes.
1. Per picture: look at `work/qa/pictures/pairs/<id with - for />.png` (original left, English right, rulers), then fix its lines.
   Look past the finding: the same fault often sits elsewhere in the picture or in its sister pictures (`bg1_sb`, `~2`).
2. Japanese left over: the wiped box was too small or in the wrong place. Wipe ALL of the old lettering: its first and last
   strokes, rim, voicing marks, dots. Measure on the original, then put the English where the Japanese stood when it fits.
   A sound effect replaces the old one in its place, as large; it is not added below it.
3. Repeated signs: every one whose kanji can be read at the game's size gets English that covers its whole plate, also when
   something hides half of it. The script names the text once; `check` accepts repeats.
4. Reading order: as above. Leave texts when each bubble's tail points to another speaker, or when they are sprites that
   appear one after the other in the right order.
5. Damage: keep plates inside the bubble or caption they belong to; prefer `heal` along the art to a flat block; never over a face.
6. `python -X utf8 tools/preview.py show ID ID..` after each round of edits, and LOOK at the result; repeat until a strict reviewer
   would find nothing. Then `preview.py check SCENE`. Don't run `preview.py pairs|game|warp`, `tools/review.py` or the build.
7. A finding that is wrong (kept on purpose, no fault in the picture): leave it, report `NOTFIXED	id	reason`.

## Repairs after the QA tour
Your prompt names findings files `work/qa/repairs/<scene>.txt`: `sheet.png  what a reviewer saw`, on screenshots of the game. A sheet has
the English on its left half and the original on its right, each moment labelled `scene or movie shot, frame`.
1. Open the sheet (Read shows it), find the fault, then the picture: for `movies/` the shot's name is in the column `shot` of
   `script/text.tsv`, and pictures of a shot lie in `2d/mv/<scene>/<shot>/`; for the other sheets `work/qa/tour_run/en/<sheet name without
   _001>/log.txt` lists the files the screen loaded. Many findings share one picture: fix it once, and its sister pictures with it.
2. Fix every fault a player could notice: Japanese left, letters cut off or on an outline, a bubble's text off-centre, clogged letters,
   art that a wipe damaged (flat blocks, lost gradients or streaks, seams, specks), wrong colours. The original is the measure. For
   damaged art undo the cause: a smaller wipe that follows the letters, `heal` with the exact colours, `join`, `copy` from a clean sister
   picture, instead of a `fill` or `clear` over everything. Text too wide: a wider bubble, two lines, a smaller size (dialogue
   never under 11), then `SHORTER`.
3. Not a fault, report `NOTFIXED	sheet	reason` (one line per cause, not per sheet): what looks the same in the original, what is up at
   another frame, what is kept on purpose (`docs/visual-qa-brief.md`, the list after "ok, not a fault"), and what is not a lettering matter.
   A label of the interface (Score, KI, Skip, Combo) on a movie sheet belongs to the agent of the menus: skip it.
4. Look at the result with `python -X utf8 tools/preview.py show ID ID..` (at most 12 at once) until a strict reviewer would find nothing, then
   `preview.py check SCENE` and `offscreen.py SCENE`. Don't run `preview.py pairs|game|warp`, `tools/review.py`, `tools/tour.py` or the build:
   the machine is short of memory, the controller does it once for everybody.
5. `gfx/letters/menu.tsv` has several writers at a time: only change lines of your own pictures, with small Edits, never rewrite the file.
   When an Edit says the file changed, Read the few lines again and repeat it.

## Report (your final message, under 40 lines)
Per scene: the last line of `check` (or what is left, which should be only the SHORTER/KEEP rows), then the SHORTER, KEEP,
MOVE and TEXT lines, tab separated, exactly in those forms.
