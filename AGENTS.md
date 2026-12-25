# Moero! Nekketsu Rhythm Damashii: Osu! Tatakae! Ouendan 2 (Nintendo DS) English translation

Skill: translate-retro-game (Claude Code: plugin, enabled in .claude/settings.json; other agents: `python tools/skill.py` prints its folder). Read its SKILL.md before ROM, text or QA work. `"$(python tools/skill.py)"` works in bash and PowerShell; never paste a `plugins/cache/<hash>` path.

## Commands (run from repo root)
- Fresh clone: `python -m pip install ndspy python-lzo numpy pillow pytest`; `git config core.hooksPath tools/hooks`; `python -X utf8 "$(python tools/skill.py)/scripts/fetch_emu.py" desmume` (and `xdelta3`)
- Build:    `python -X utf8 tools/build.py`        -> build/osu-tatakae-ouendan-2_en.nds (checks the dump against `rom.sha1` first)
- Check:    `python -X utf8 tools/check.py`  (tests + lint; the pre-commit hook runs this)
- Smoke:    `python -X utf8 "$(python tools/skill.py)/scripts/emu.py" build/osu-tatakae-ouendan-2_en.nds --out work/qa/smoke --route tools/routes/boot.txt --smoke`
- Setup:    `python -X utf8 tools/setup_check.py`  (build + skill doctor + guard + smoke)
- Warp:     emu.py as in Smoke, but `--script tools/debug/warp.lua --var "SCENE='card_OS05'" --frames 900 --sheet` instead of the route; scene names in `tools/debug/scenes.tsv`, several at once: `tools/debug/explore.py` (never ask the user to play to a scene)
- Shots:    `python -X utf8 tools/debug/view.py "s05/IN_*"` shows any movie shot in the game's player (names: `tools/movies.py --list`)
- Pictures: `python -X utf8 tools/gfx.py extract [ID..]` -> indexed PNGs in `work/gfx/jp/` (ids: `script/graphics.tsv`)
- Debug check: `python -X utf8 tools/debug/check.py`  (4 minutes: all scenes, edited saves, all shots)
- QA tour:  `python -X utf8 tools/tour.py run` (JP and EN, only runs whose pictures changed), then `sheets`, `review`, `check`; movie shots: `tools/debug/view.py --stale --hold 0 --every 20 --jobs 3 --out work/qa/view_en`
- Picture checks: `tools/shotcheck.py` (text hidden on screen), `tools/palaudit.py` (palettes), `tools/leftover.py` (Japanese left), `tools/order.py`, `tools/offscreen.py`
- Release:  `python -X utf8 tools/release.py --version X.Y` (added in phase 9; patch + verify; never publish without the user)
- Clean:    `python -X utf8 tools/clean.py` (published projects: lists rebuildable/downloadable files; `--yes` deletes)

## Paths
- Original ROM: `rom/Moero! Nekketsu Rhythm Damashii - Osu! Tatakae! Ouendan 2 (J)(Independent).nds` (gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`). In bash, single-quote the name (`!`). Emulator: this repo's own copy in `tools/desmume/` (DeSmuME QA fork, latest release, installed one in `tools/desmume/SOURCE.txt`, https://github.com/mtlgames/desmume/releases; gitignored; default settings work). Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.
- Text: `script/`. Tables: `tbl/`. Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`.

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: dispatch the agent types (translator, reviewer, visual-qa, playtester, graphics) shipped by the plugin as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose: their short tool list cuts each agent's start-up context from ~43k to ~9k tokens.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, and update `docs/status.md`.
- The title takes a touch (`t128,96`) from about frame 900 of a cold boot; a touch at frame 600 is ignored. Run `emu.py --selfcheck` with `--mash-key t128,96 --frames 200`.

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
