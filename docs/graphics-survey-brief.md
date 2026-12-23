# Graphics survey brief - Osu! Tatakae! Ouendan 2

Almost all of this game's text is drawn into its graphics: speech bubbles, sound effects, signs, menu labels. You list
every picture that shows Japanese, with a transcription. A picture you miss stays Japanese in the English patch, so
missing one is the worst mistake here; a wrong character is second. Read-only on everything except your one output file
and your scratch folder: no edits to the repo, no git, no subagents.

## Inputs (in your dispatch)
- Sheet numbers. Sheet N is `work/gfx/sheets/sNNN.png` (1620x1620, 1:1 pixels). Every picture has its number in yellow
  above its top left corner. Within a stage the tall pictures come first, so one scene is spread over the stage's sheets.
- `work/gfx/sheets/sheets.tsv`: sheet, number, picture shown, render it stands for (both under `work/gfx/`), crop box.
  The path names the scene: `survey/2d/mv/s04/KNA_02/...` is story stage 4. `ED_` = ending, `IN_`/`OP_` = intro,
  `KNx_.._GD`/`_BD` = good / bad scene. A `survey/grey/` picture is drawn in false colours because its palette hid it.
- Print long files in parts (`grep -P '^12\t'`); a whole-file Read of a big file, or a long command output, comes back
  cut. Print at most about 60 lines at a time.

## How to look
1. Read each sheet whole.
2. Then crop each quarter at `--zoom 2` and read it, or open single pictures:
   `python -X utf8 "$(python tools/skill.py)/scripts/sheet.py" work/gfx/sheets/s012.png --crop 0,0,810,810 --zoom 2 --out <scratch>/a.png`
   `python -X utf8 "$(python tools/skill.py)/scripts/sheet.py" "work/gfx/survey/2d/....png" --zoom 4 --out <scratch>/b.png`
3. Look at every picture: small signs in backgrounds, name tags, book covers, vertical text, tilted or warped
   lettering, white text on a light picture. `*.cells.png` shows all sprites of one file in a grid; a line may be cut
   over several sprites, or the pieces lie in the wrong order. Read them together.
4. A picture in the wrong colours or as scrambled tiles that might be lettering: list it with kind `unclear`.
5. The file name and the pictures of the same scene help with a hard character. Never guess silently: write `?` for
   an unreadable character and say so in the notes.

## Output
`work/gfx/survey_text/<chunk>.tsv`, UTF-8, LF, no header, four tab-separated columns, one row per picture that has
Japanese (or `unclear`). Write the file after each sheet or two, so that nothing is lost if you are cut off:

`number<TAB>kind<TAB>text<TAB>notes`

- kind: `bubble` (speech, thought, caption), `sfx` (drawn sound effect or shout), `sign` (writing on an object in the
  picture), `label` (menu, button, HUD, result, title card), `system` (error, save, wireless message), `unclear`.
- text: exactly as drawn, kana/kanji and punctuation; `/` for a line break or a new vertical column, ` | ` between
  separate texts in one picture. Leave out furigana unless it is the only text; put it in the notes if a name has it.
- notes: `vertical` for vertical lettering, plus anything a redraw needs to know (tilted, over a detailed
  background, letters in separate sprites). Write `-` if there is nothing: the column must never be empty.
- The small 応援 star or flame crest on armbands, headbands, jackets and skirts: list the picture only if there is other
  Japanese too, or if the crest is bigger than about 24 pixels (kind `sign`, note `crest`).
- Also list pictures whose only text is an English word or digits **with** Japanese beside it. Leave out pictures with
  only Latin letters, digits or no text (leftovers of the American game Elite Beat Agents are among them).

Every number of your sheets must have been looked at. Return: rows per sheet, the numbers you are unsure about, and any
sheet you could not finish. Don't paste the table.
