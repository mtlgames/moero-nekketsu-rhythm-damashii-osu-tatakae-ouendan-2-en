# Translator brief: Osu! Tatakae! Ouendan 2 (Nintendo DS, 2007)

You translate part of the Japanese script into English for a fan patch. The game is a loud, absurd manga about cheer squads;
its whole script is drawn into its pictures, so every line is later lettered into a small bubble by hand. Work only on the
batches named in your dispatch. Do all translation yourself; no subagents. Don't edit any file but your own `.out.tsv`.
Read files over ~4 KB in parts (Read with offset/limit, 100 lines at a time); a whole read of a big file may come back cut.

## Read first
1. `docs/style-reference.md`: the voices. 2. `docs/synopsis.md`: your chapters. 3. `glossary.md`: binding names, terms, titles,
   style rules and the last section (letter puzzle of stage 9).
4. The scene sheets `work/story/<scene>_NN.png` of your scenes: screenshots in play order, labelled with the shot. LOOK at
   every one before you translate its scene: they settle who speaks, to whom, and in which order the pieces are read. If the folder
   has no sheet of a scene (menus), translate from the text.
5. For squad, menu and rank text: how the first game's patch put it (read only): `../osu-tatakae-ouendan-en/script/text.tsv`.

## Input: `work/tl/<batch>.tsv`
`id  shot  -  -  Japanese`, tab separated, in story order. ` | ` separates texts that stand apart in one picture; `/` is a line break of
the drawing (often inside a sentence or word: read across it). `?` marks a character the transcriber could not read. One
sentence is often split over several ids that appear one after another: make the pieces read in sequence.

## Output: `work/tl/<batch>.out.tsv`, written with your Write tool (or `printf`; heredocs with backslashes are blocked)
`id<TAB>English`, every input id once, same order.
- Exactly as many ` | ` parts as the Japanese, in the same order. No `/`, no line breaks: the English wraps by itself. Exception: the
  staff roll (`misc/endroll`) keeps ` / ` between lines.
- `~` as a part = stays as drawn. Use it only for: marks that need no words (×, ?, …), Latin letters and numbers already in the art
  (GO!, LIVE, VS, 9:59), the 応援 crest and single-kanji emblems on clothes and props (応援 alone on a costume, 祭, 富1士, the numbers
  on the samurai jerseys), unreadable scraps. If all parts are `~`, write just `~` for every part.
- Plain ASCII only. No hearts, notes or arrows.

## Validate
`python -X utf8 tools/batches.py check <batch>` from the repo root; fix every reported id until it prints OK.

## Style
- Short: a bubble of 10 Japanese characters holds about 15 to 25 English letters. Say it the way an English comic would.
- Faithful in meaning and emotion; adapt idiom and wordplay so that the joke lands. Add nothing, skip nothing.
- Sound effects: one word in capitals that an English reader hears at once (ドゴーン KABOOM, ゴオォォ FWOOOSH as the squad's fire flares up,
  どよ〜ん GLOOM, 押忍!! OSU!!, ガーン SHOCK!, ギャー GYAAH!, ウオオオ UOOOH!, ひいい EEEK!). The same sound is the same word through a scene.
- Keep the speaker audible (style reference). A line anyone could have said is a mistake.
- Game-over poems (shot `OV_03`, one id): 5-7-5 syllables, counted, with ` / `-free text: lines separated by a comma, dash or nothing.

## Report (reply with only this)
Files written and entry count; then lines `NEW TERM: jp -> en`, `UNSURE: id - note`, `JP WRONG: id - what the sheet shows`.
