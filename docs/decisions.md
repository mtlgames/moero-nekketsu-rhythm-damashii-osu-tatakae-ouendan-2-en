# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

D1-D8 come from the owner's standing answers in the harness prompt (2026-12-23), except D4, which is the skill's default.

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-23 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western order (given name first). |
| D2 | 2026-12-23 | Romanization source for names | official art, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons. |
| D3 | 2026-12-23 | Credits | stay Japanese, translate | English. |
| D4 | 2026-12-23 | Abbreviations | engine work first (default), abbreviate | Skill default, not asked: full names and terms, engine work before shortening. |
| D5 | 2026-12-23 | Graphics text left in Japanese | none (default), list | Translate all of it (titles, menus, banners, cards). The original Japanese logo stays only if it has no official English version. |
| D6 | 2026-12-23 | Specs and plans | need approval, pre-approved | Pre-approved: go through every checkpoint without asking. Never run `gh release create` or change the repo's visibility; the run ends at a built and verified release zip. |
| D7 | 2026-12-23 | Existing saves or savestates | list | None provided; build the debug tool as usual. |
| D8 | 2026-12-23 | Review agent | `agent[:model[:effort]]` | `claude:claude-opus-5-6:high`. |
| D9 | 2026-12-23 | Download Play children (`data/rom/tutorial.srl`, `trial.srl`): their pictures repeat the tutorial and one stage | translate them too, leave them | Default, **not yet confirmed by the owner**: leave the children as they are. Each carries Nintendo's signature, so an edited one will probably be refused by unmodified consoles and the feature would be lost. The titles in `mb_*.txt` are outside the signature and are translated. To revisit: say "translate the children" and their inventory rows (`nested/...`) come into scope. |

D10-D19 are the agent's choices (pre-approved by D6; the user can overrule any of them). They repeat the rulings of the first
game's project, so that both patches look alike.

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D10 | 2026-12-24 | Emblems and tiny signs | redraw all, keep all, keep only emblems | The squads' 応援 crest, the robot's 富1士, the numbers on the samurai jerseys and single-kanji emblems on costumes and props stay as drawn: they are logos, not text to read. So does lettering that nobody can read at the game's size (under about 6 pixels). Everything else is redrawn. The list, with a reason each: `script/keep_jp.txt` (whole pictures), `script/keep_parts.tsv` (parts). |
| D11 | 2026-12-24 | Title | English logo, original logo | The game has no official English title, so by D5 the brush logo stays; "Touch to Start" and the other lines under it are English. |
| D12 | 2026-12-24 | Staff names | official spelling, usual reading | Official or well-known spellings where there is one; the others are the usual reading of the kanji and may be wrong for a person. No source with the romanised credits could be opened (Wikipedia has only the songs, MobyGames refuses automated access). |
| D13 | 2026-12-24 | Lettering, and lines too long for their picture | fonts and sizes as in the first game | Horizontal English everywhere: Boogaloo in bubbles, Mouse Memoirs in narrow ones, Bangers for big effects. Dialogue never under 11 pixels: the box is moved or widened first, then the line is reworded shorter without losing its point. |
| D14 | 2026-12-24 | Signs inside the art | keep, one per picture, every readable sign | Every sign a player can read is lettered, also when it stands several times in one picture. Lettering on tags, bands and signs (also a phone's display) may go under 11 pixels when the sign itself is smaller; each such text is listed with its reason in `script/small_text.tsv`, and a test fails on any other. |
| D15 | 2026-12-24 | Two captions of one sentence side by side | keep the Japanese places, swap, stack | Swapped or stacked so that the English reads left to right, top to bottom. Not swapped: bubbles of two speakers (when both are up at once, their words read in either order), and bubbles that come up one after the other. |
| D16 | 2026-12-24 | A line the game spells one sprite at a time, from right to left | one word on one sprite, letters on the Japanese places, move the sprites | One word on each sprite. Its cell gets a new box beside the sprite's place (`cell` in `gfx/letters/`), so that the words land in rows and appear from left to right; only where that doesn't work are the sprites moved in the movie file (`gfx/places.tsv`). |
| D17 | 2026-12-24 | Text that something in the picture hides | move all text into the open, accept what the original hides | A line of dialogue must be readable in at least one frame. Background signs and effects may stand behind people and bubbles where the Japanese did. |
| D18 | 2026-12-24 | Stage 9's letter puzzle (すこし/おくれる comes out as おすし/くわせろ) | literal, new puzzle | A BIT LATE comes out as I EAT A BLT: a true anagram, still about food. The letters that float through the stage are its letters. |
| D19 | 2026-12-24 | Names with a joke in them | translate, romanise | Personal and ring names are romanised, the joke goes into the lines around them; names of things (King Soggy, Ogre Island, Clippers Only Moriyama) are translated. |
| D20 | 2026-12-24 | Captions of the stage previews | English straight on the repaired art, a big plate, a slim band | A slim black band with gold rules, only as high as the caption, on all 76 previews. The art under the Japanese caption could not be rebuilt without smears, and a big plate hid a third of the picture. |
| D21 | 2026-12-25 | The dots that blink behind "Waiting for the host" and the like | dots in the picture and the game's own switched off, reword the lines to end where the Japanese did, move the game's dots | The game's dots stay alive and the build moves them behind the English words (`script/dots.tsv`, `tools/dots.py`); the words are lettered without dots. |
| D22 | 2026-12-25 | Text that the screenshots show partly hidden | move all, accept all, judge each beside the original | Each of the 116 found was looked at beside the original. What only the English hid was moved; what the original hides too is listed with its reason in `script/hidden_ok.tsv`, and `tools/shotcheck.py` fails on any other. |
| D23 | 2026-12-25 | The big brush characters over the faces of the countdown (参弐壱) and the results (大成功, 今一歩) | rebuild the art behind them, a bright red burst, letters only, a dark burst | A dark red burst with a black rim, just as big as the character it replaces, clipped to the slanted panel, with the English on it in the colours of the original. The art behind the characters is nowhere in the ROM: every rebuilt cap and forehead came out smeared. |
| D24 | 2026-12-25 | The 連 after the running count of a song | Combo cut to "Com", Combo in tiny letters, change the size of the drawn quad in the code, Hits | "82 Hits". The game draws only the left 20 pixels of that texture. Everywhere else 連 stays Combo. |
| D25 | 2026-12-25 | Release 1.0: notes left open by the review agent (phase-6 pictures) and by the playtesters | redraw every one, rule each | Default under D6, not asked: real damage and Japanese left were fixed (four stage previews, a cough, a dog's chest, the white save screen); the rest ruled one by one, with reasons, in `docs/bugs.md` and `work/qa/pictures/verdicts/zz_controller_*.tsv`. |
| D26 | 2026-12-26 | Publish release 1.0 | - | The owner played the build, found nothing to report and asked to publish: repo public, release `v1.0`, then clean up. |
