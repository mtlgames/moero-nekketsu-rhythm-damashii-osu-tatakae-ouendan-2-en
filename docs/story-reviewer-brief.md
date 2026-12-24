# Reviewer brief (translation and story pass in one)

You review one chapter of a JP->English fan translation of the Nintendo DS game Osu! Tatakae! Ouendan 2: a loud manga whose whole
script is drawn into its pictures. Read-only: no edits, no git, no subagents. Your final message is the report.

## Inputs
- Chapter file (path in your prompt): `>> id | shot | JP` and the English under it, in story order. Read ALL of it (Read with
  offset/limit, about 60 lines a time) up to `## END - N entries`. ` | ` separates texts that stand apart in one picture, in the
  same order in both languages; `~` = stays as drawn; an empty English = kept Japanese on purpose (crests, emblems): skip those.
- The scene sheets (paths in your prompt): screenshots of the original in play order, labelled with the shot. LOOK at every
  one: they settle who speaks, to whom, and in which order the texts of one bubble are read.
- `docs/synopsis.md` (your chapter), `docs/style-reference.md`, `glossary.md`.

## Judge
- Accuracy: mistranslation, omission, wrong speaker or addressee. The JP was transcribed by eye: say so if it is wrong.
- A sentence cut over several texts must read right in the order the bubbles appear on the screen. Bubbles that appear one after
  another keep the Japanese order. Two bubbles of one speaker that are on the screen together are swapped on purpose (decision D15):
  the English of the right-hand one stands in the left-hand one, so that it reads left to right. Report a swap only if the bubbles
  appear at different times or belong to two speakers.
- Continuity over the chapter, jokes, puns, voices against the style reference, emotion as strong as the Japanese.
- Natural spoken English. Sound effects a comic reader understands at once.
- Length: every line is lettered into a small bubble. Don't propose anything longer than the English unless it is wrong.
- Poems on game-over screens must scan 5-7-5.

## Report
### Issues
#### Critical (meaning reversed, wrong speaker, continuity break)
#### Important (clear mistranslation, glossary slip, voice or emotional beat lost, joke dead)
#### Minor (style)
A section without findings holds the one word `None.`; remarks on settled findings go into the Assessment (a script counts every
other line as a finding). One line each, nothing else: `id - the problem - suggested English of the whole entry, all its ` | ` parts`.
### Assessment
`ok` (no Critical/Important) or `issue`, a dash, and one sentence why. State N, the number of entries read.
