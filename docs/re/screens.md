# Screens, game state, save and movie player

All addresses: decompressed ARM9 (base 0x02000000, ARM code) or an overlay (`ov0`-`ov6`, slots in `files.md`). Annotated
disassembly of all of it: `python -X utf8 tools/debug/disall.py` -> `work/dis/`. Verified by `tools/debug/check.py`, which
warps to these screens, unless marked (guess).

## Screen manager
Main loop hook **0x02056B24**: r0 = what the live screen's update returned, r5 = the manager. Manager +0x14 = live screen
object, +0x18 = previous number. Screen object: +8 number, +0xC state, +0x10 frame counter, +0x38 button list, +0x40
button count, +0x44 movie list player; vtable +4 destroy, +0xC init, +0x10/+0x14/+0x18 updates, +0x1C state change.

Update return codes: 0 = stay, `0xE0010000 | number` = go to that screen. The warp writes a "go" code into r0, so the game
does its own teardown and loads the right overlay itself. Factory 0x02055428; overlay by number: 0x800 -> ov3, 0x1000 ->
ov4, 0x2000 -> ov1, 0x4000 -> ov2, 0x8000 -> ov0. "Go" routine 0x02056174.

| Number | Screen | Number | Screen |
|---|---|---|---|
| 1 | logos | 0x2, 0x4 | "please wait, the game is starting" with a bar (wireless) |
| 7 | headphone notice, the first screen | 0x3 | unknown: a warp to it never arrives |
| 0x2000 | title | 0x4000 | options |
| 0x2001 | main menu | 0x4001 | erase save |
| 0x2002 | difficulty | 0x4002 | settings |
| 0x2003 | stage map and stage card | 0x4003 | records |
| 0x2004 | "come back later" after leaving (`misc/close`) | 0x4004 | rank title |
| 0x2005 | rank up (`rnk/LV_00`-`11`) | 0x4005 | send the demo: menu |
| 0x2006 | new area of the map (`block/<0-7>_<d>`) | 0x4006 | album menu |
| 0x2007 | bonus stage added (`bonus/<stage>`) | 0x4007 | album pages and pictures |
| 0x2008 | last area (`block/7_<d>`) | 0x4008 | album: difficulty |
| 0x2009 | staff roll (`misc/endroll0`; all cleared: `endroll1`, `misc/allclr`) | 0x4009 | replays |
| 0x8000 | play | 0x400A | "replay data is broken" (reports itself as 0x4002) |
| 0x8001 | tutorial (reports itself as 0x8000) | 0x400B | receive a replay (reports itself as 0x4002) |
| 0x8002 | intro scene | 0x400C | sending the demo |
| 0x8003 | finale's outro (`outro/OS15B`) | 0x800 | wireless menu |
| 0x8004 | clear scene | 0x801 | host or join |
| 0x8005 | game over and "again?" | 0x802 | play against a replay |
| 0x8006 | results | 0x803 | team or part choice |
| 0x8007 | save the replay | 0x804 | host lobby, one cartridge |
| 0x1000, 0x1002 | looking for a host (versus, co-op) | 0x805 | host lobby, a cartridge each |
| 0x1001 | waiting for the start | 0x806 | waiting panel |
| 0x1003, 0x1004 | panel; "waiting for the other players" | 0x807 | wireless results |
| 0x1005 | connection lost | 0x808, 0x809 | difficulty, song list |

- A warp may leave the headphone notice 30 frames after it appears; passing the title sets the displays and the sound the
  way the menus expect.
- Wireless screens need the host lobby 0x805 first (it creates the link object), then link state 6 and four made-up
  players (`fake_link` in `warp.lua`). Without them the game goes to 0x1005 or crashes.
- With made-up players the versus song list (0x809, mode 2) stays hidden although the code fills it, and 0x806 and 0x1003
  show an empty lower screen. Their pictures can only be checked in the files, or with two linked consoles.
- Versus game over (`govr/OM01`) draws garbage after a warp loss. Whether a real match can end there is unknown.

## Game state: G = [0x020A7A88] (0x020D70FC once running)
+0 difficulty (0-3, 4 tutorial), +4 team (0 ours, 1 the rivals; the map sets it), +0xB0 time of the failure (a review starts
600 before it), +8 stage 0-18, +0xC map area, +0x7C/+0x84 table and count of the song's parts (4 bytes
each, s16 at +2: 0 = went badly), +0xCC mode (0 alone, 1 co-op, 2 versus), +0x158 full life (0x3E8000).
Player block +0xD0 (0x44 bytes; versus teams at +0x174 and +0x1B8): +0x14/+0x18/+0x1C life, +0x26 best combo, +0x2A.. u16
counts of 300, 100, 50, miss, +0x38 激, +0x3A 喝, +0x3C score. Life at or below 0x1000 = game over.
+0x170 four player slots, +0x202 + i*0x1A players (+0 present, +4 slot, +6 name in UTF-16).

Next-screen object N = [0x020A7FB4]: +7 the bonus stage 0x2007 announces, +0xB the album part 0x4007 shows (7 stages, 8
areas, 9 special). 0x0207DF88 picks the next screen.

Stage order (0x02092018, 8-byte names, TUT first): OS01, OS02, OS04, OS06, OS08, OS10, OSB02, OS11, OS03, OS07, OS14, OS12,
OS13, OS05, OS15A, OS15B, then the bonus stages OSB03, OSB01, OS09. Versus songs: OM names at +0x140. Map area of the 16
story stages: 0, 1,1,1, 2,2,2, 3,3,3,3, 4, 5,5, 6, 7. Bonus stages open at rank titles 4, 6 and 9 (0x0208FB3C).

- The map (0x2003): object at screen +0x54, +0x30 + 4*i = the person of stage i, +0x7C the chosen one. Setting it opens the
  card. OS15A has no card and no clear scene: choosing it starts the finale at once (0x020ABD84), and OS15B follows. OS15B's
  intro list holds only a "forbidden" sign (shot `test/test`), a leftover: not a scene to translate.
- Clear scene list `clr/<stage>_<d>` + `SG` (every part went well), nothing (mixed) or `BD` (every part badly).
- Rank title: total of the best scores against 400k, 1.5M, 3M, 6M, 10M, 15M, 20M, 25M, 35M, 50M, 70M, 100M (0x0208FBBC).
- Result rank (0x02057F84): percent = (300 x4 + 100 x2 + 50) * 100 / (all x4); S from 95 without a miss, A 90, B 80, C 70.

## Save: S = [0x020A7A84] (0x020D7388 once running), 0xCF4 bytes
`tools/debug/save.py` builds the game's own first save byte for byte (`tests/test_debug.py`).
+4 = 1, +0xD vibration cart seen, +0xE vibration on, +0xF replay play open (guess); records from +0x10: 19 stages x 4
difficulties x 0x28 bytes (three best scores s32, -1 = none; u16 counts 300, 100, 50, miss, best combo, 激, 喝; +0x1D state 0
closed, 1 open, 3 cleared; +0x1E every part went well, which puts the picture in the album; +0x1F three ranks, 0-4 = S-D);
+0xBF0 + d the last area scene seen; the rest is zero in a new save and unknown.

Chip (0x40000 bytes): `--BKUPDEV HDR--`, S at 0x10, CRC-16 (0xA001, start 0); replay index at 0xD06, 20 x 0x3C bytes, then its
CRC; replay i at 0x11C6 + i * 0x2E04, 0x2E00 bytes and a CRC (0x0207C1FC); a second copy of S + CRC at the very end.

## A song playing by itself
Verified: whole songs from intro to results. Options of `warp.lua` in capitals (all listed at its top).
- 0x020BAAD0 scores a note, result 0-3 = 300, 100, 50, miss. Its callers have the result at 0x020BA404 (u16 in the note at
  +0x42, beats), 0x020B7900 (r7, slides) and 0x020BD848 (r4, spinners): HIT. A spinner is only won by turning it: SPIN.
- 0x020B3C40 (r2 = notes in a row) brings the cheerleader (`cbf*`) at 30, 60, 100, 150, 200 .. 600 (0x020BFD64): COMBO.
- On easy, low life brings the captain (`chf_*`, 0x020B1720, from 0x020ACD64) instead of a game over: FAIL with DIFF=0.
- 押忍!/GO! (`osu_text`) comes when a spinner is over. The results show a thumbnail per part only after a real game.
- Names by number: `cbf1<n>` and `cbf2<n>` with n = difficulty d, + 5 for the rivals; `cbf18` the second half of OS15A,
  `cbf2d` OS15B;
  `CHRCNTR<team><d>0` the leader, `CHRSIDE..` the others, `CHRMBTL..` versus characters; `_t<d>` menu backdrops;
  `M0x_<team><d|l|w>` versus results (draw, lose, win); `chf_*0<team>` captains.
- A dialog (`data/menu/*.gui`) shows the controls named `<state>--`: state at 0x0207F518 (r2), DIALOG sets it. SWAP loads one
  file in place of another: that shows the dialogs and backdrops of wireless play. SEND = connected consoles in `demo_send`.
- A layout is a list of `GUI_CTRL` records. x and y of the middle: int32 << 12 at +16 and +20 of a record (y counts through both
  screens, 0 to 383). The last 33 bytes start with the part of the texture shown: x, y, width, height, each int32 << 20. Messages
  (`dlg_msg*`, `abort_msg`, `msg_*`, `dlg_delete`) are strips of 14 rows of one texture 256 wide, so a texture column is a screen
  column; ink past a strip's edge shows up in the next message. The blinking dots (`dlg_dots*`) are a record of their own at a
  fixed place: `tools/dots.py` moves it behind the English words.
- Cheats on code that runs once need `emu.py --debugger`; the fast emulation skips such hooks without a word.

## Movie player
- The shot viewer's clock stops after about 3,200 frames. For the credits (18,000 frames) warp to `ending`.
- `data/mov/*.oml_` and `data/seq/*.oml*` are play lists: a list version, then the count of shot names at +12 (version below
  2) or +36, names, and a timeline. `data/mov/**/*.omv_` is one shot (`graphics.md`). `tools/movies.py --list` shows all.
- List player: +0 timeline (16 bytes per entry: start frame, then shot indices), +0x14 shots; shot +4 = length in frames.
- Shot open 0x0205F6B8 (r1 = name, 0x20 writable bytes on the stack). `tools/debug/view.py` hosts any shot in the intro
  screen by swapping that name: all 2,078 shots play, each with the length its file gives.
- File open 0x0202F1DC (r1 = path). Texture load 0x0203708C (r1 = name, r2 = format, r3 and [sp] = log2 of the sizes
  minus 3): `tools/debug/texlog.lua`.
- 155 shots are in no list (`tools/movies.py`), among them `preview/*` and `rnk/*`, which code opens by name.
