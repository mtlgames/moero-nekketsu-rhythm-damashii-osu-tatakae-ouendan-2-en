# Polish

Small points the reviews left open; phase 7 fixes each or waives it with a reason, and ticks it. The notes on pictures are
the last `ok ... minor: ...` line of each picture in `work/qa/pictures/verdicts/`, grouped here: 1,364 of 2,540 pictures at first,
1,235 after the last round. The notes of the last round were gone through as well: about 490 speak only of small type or text
close to its outline (sorted by their words), the others were read one by one. What the groups below didn't cover was fixed.

## Text

- [x] `s08/KNC_04_GD` (bg3_s, bg2_s): both bubbles stand together for about 3 seconds, right one first; a text that works in either order: `Ahhh...` / `BLISS!`. Fixed.
- [x] Reading order, after the second outside review of phase 7. Every shot with two or more texts was gone through with
  `tools/order.py list`, 176 shots and the opening strips in question were looked at as the game plays them, and all pictures swapped
  for a reviewer were checked: swapped only if both bubbles come up together.
  - Both up at once and backwards, now swapped: `s10/KNA_03_GD`, `s10/KNB_02_GD`, `s10/ED_02`, `s11/OP_01_02`.
  - `s07/KNB_07_GD`: "Thank you..." went to the other bubble when the second one came up; it stays in its own again.
  - Now words that work in either order: `s08/KNA_02`, `s02/KNA_04` and `s02/KNB_04` (the four share one caption), `s15/KNE_05`,
    the "Big bro!!" of `s04/KNA_07_BD`, `s04/KNB_06_BD` and `s04/KNC_06_BD`, `sb03/ED_04`.
  - `tests/test_order.py` fails on a sentence cut with dots or a comma that reads backwards, and on a text that changes its bubble.

## Pictures: fixed

- [x] Text that touches the outline of its bubble (about 500 notes, most of them "close to"): `tools/tidy.py` measured every straight text on a plain ground. 325 touched; 185 were moved, 60 set one size smaller.
- [x] Specks of the old lettering in the white of bubbles: the same tool filled 259.
- [x] Dirty, greyish or broken outlines, doubled full stops in the menu messages, specks between words: a mistake in `letter.py` mixed the soft edge of every coloured outline with black. Fixed for all lettering.
- [x] The blue brush ring behind the menu texts (16 backgrounds) was redrawn as a polygon: now the original one, put together from the pictures that share it (`join` in `letter.py`). The rows of dark dots from the old letters' soft edge that were left inside it are gone too, and a grey line at the paper's right edge on three of them.
- [x] The "Left" and "Those Days" buttons were orange beside red ones; now one red.
- [x] Dark dashes on the Yes and No buttons after a failed song; ticks over the difficulty plates; specks above "Choose your difficulty!".
- [x] The two "Skip" labels of the touch texture had yellow letters; now red on white like the others.
- [x] Rank plates: second lines on the plate's frame; all plates now one size smaller (the two framed ones two sizes).
- [x] `s08/KNA_05_BD`: the red burst beside SLAM had been wiped out with the Japanese; it is back.
- [x] The co-op song strips had lost their art up to the note sign; the plain ground now starts at the title. The unlit versus and co-op buttons had plates over their emblems; now only a dark edge around the words.
- [x] Main menu: the crowd on "Cheer Together" had no heads, "Options" had a square end; red smears on the sky of `stgsel_chr03_2`.
- [x] `s14/IN_01_n`: book titles lie on their covers at the covers' tilt.
- [x] `s11/OP_05_06`: OUENDAAAN!! covered the old man's eyes; smaller and higher now.
- [x] Dialogue and captions lettered at 8-10 pixels: "HMPH!" and "OWWW!" (s05), "Brochure!" (s01), "Kaede-san!" (s08, twice), "Wh-" (s15), "PHEW" (s10) and the two owners' names (s13) are at 11 or 12 now, their bubbles or plates widened where needed.
- [x] `s01/KNC_03_GD`, `s01/KNC_03_BD`: the two halves of the answer stood in swapped bubbles, although the bubbles come up one after the other (D15); now "A priceless", then "treasure!", and "My sworn enemy!", then "Dammit!".
- [x] A dot between the two words on the four difficulty plates ("Daring:Cheer"); a false comma after "Hair" (`s10/IN_02_x`); specks beside ORANGES (`SB03/KNB_03`, `sb03/PLB_NL`).

## Pictures: waived

- [x] Text that still touches its outline (80): the bubble has no more room, and one size smaller is no longer readable on the DS. Every word is whole.
- [x] Type small for its bubble, narrow or tightly set: English words in bubbles drawn for upright Japanese. All of it is readable; dialogue and captions are at 11 pixels or more. Signs, labels and phone displays that are smaller (decision D14) are listed with a reason each in `script/small_text.tsv`; `tests/test_pictures.py` fails on any other text under 11.
- [x] A comma that looks like a full stop: the font's comma at 11-14 pixels.
- [x] Caption bands, bursts, name plates and signs that cover some art (previews, `cmc`, shop signs): the English is longer than the Japanese; the plates keep clear of faces.
- [x] Flat or slightly blotchy repairs, lost brush strokes, wood grain or gradients where Japanese stood on drawn art; small steps or notches in outlines: seen only beside the original, most for a second or two on the screen.
- [x] Lettering upright or level on tilted signs, flat grey title shadows, single stray pixels on art: the same.
- [x] Motion lines gone with the sound effect they stood beside (`s06/KNB_03_GD`, `s08/KNA_05_BD`, `s09/KNA_05_BD`, `s15/IN_02`): the word carries the meaning.
- [x] Tiny background writing left as drawn: `script/keep_parts.tsv` has the reasons.
