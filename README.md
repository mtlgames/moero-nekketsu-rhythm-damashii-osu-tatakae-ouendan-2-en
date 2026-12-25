# Osu! Tatakae! Ouendan 2 English translation

Unofficial English fan translation of **Moero! Nekketsu Rhythm Damashii: Osu! Tatakae! Ouendan 2** (Nintendo DS,
Nintendo / iNiS, 2007): the source text and tools that build the patch.

**Just want to play?** Download the patch from [Releases](../../releases) and follow its README. This repository holds
no game data you can play; you need your own dump of the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Dialogue and story | Translated (all stages, openings and endings) |
| Menus and system messages | Translated, wireless screens included |
| Title screen and graphics with text | Translated; the brush logo, some crests and marks too small to read stay Japanese |
| Credits | Translated |
| Download Play (the tutorial and trial sent to another console) | Left in Japanese |
| Songs | The original Japanese recordings |

Tested in the DeSmuME emulator, not on a real console. Start the patched game from power-on (no savestates made with
the Japanese game). Base ROM: 134,217,728 bytes, CRC32 `68E3B021`, MD5
`1cf939cdb85b257fcce93c8716993d38`, SHA-1 `aaa518e816fff9d9b878c8a9e0ee242a6cdc8697`.

Known issues: see [Issues](../../issues).

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English. Translation fixes go here. |
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python build chain: extract, insert, lint, release. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Build your own patched ROM

Needs Python 3.12+ and your own dump of the Japanese game.

```sh
git clone https://github.com/mtlgames/moero-nekketsu-rhythm-damashii-osu-tatakae-ouendan-2-en
cd moero-nekketsu-rhythm-damashii-osu-tatakae-ouendan-2-en
# copy your dump to: rom/Moero! Nekketsu Rhythm Damashii - Osu! Tatakae! Ouendan 2 (J)(Independent).nds
#   (134217728 bytes, SHA-1 aaa518e816fff9d9b878c8a9e0ee242a6cdc8697; the build refuses any other dump, see rom.sha1)
python -m pip install ndspy python-lzo numpy pillow pytest
python -X utf8 tools/build.py                          # -> build/osu-tatakae-ouendan-2_en.nds
python -X utf8 tools/check.py                          # tests + text lint
```

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text in `script/` is Nintendo's and iNiS's and is included
only so the translation can be checked against it. Osu! Tatakae! Ouendan 2 is (c) 2007 Nintendo / iNiS; this project is
not affiliated with them. Do not share patched ROMs.

The translation was made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
