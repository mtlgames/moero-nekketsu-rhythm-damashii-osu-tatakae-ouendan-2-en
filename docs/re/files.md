# ROM layout, files and compression

Tool: `tools/nitro.py unpack` writes every file decompressed to `work/unpacked/` and the Download Play children to
`work/nested/`. The first game's repo (`../osu-tatakae-ouendan-en`, same studio and engine) solved many of the same
problems: read its `docs/re/` and `tools/` before inventing something. "First game" below means a fact proven there only.

## Layout (verified: read from the header and the FAT)
- 128 MiB image, used size 0x7D6AF40 (header 0x80), then only 0xFF: 2.6 MB free. No signature after the used area.
- ARM9 at 0x4000: 0x586D0 bytes stored, RAM 0x02000000, entry 0x02000800. ARM7 at 0x80600: 0x286B0 bytes, RAM 0x02380000.
- 7 ARM9 overlays (table at 0x5C800, files 0-6, all compressed). They share two RAM slots:

| Overlay | RAM | Size | What (from the path strings in it) |
|---|---|---|---|
| 0 | 0x020A80A0 | 0x8BA0 | intro, stage clear, game over, results, tutorial buttons |
| 1 | 0x020A80A0 | 0x60E0 | title, main menu, difficulty, stage map, staff roll, bonus movies |
| 2 | 0x020A80A0 | 0x7940 | options, records, gallery, replays, sending the demos (Download Play host) |
| 3 | 0x020A80A0 | 0x70C0 | wireless play with several cartridges, versus host for one cartridge |
| 4 | 0x020A80A0 | 0x4EA0 | wireless menus of the one-cartridge game, connection errors |
| 5 | 0x020B0CC0 | 0xFAA0 | play: markers, meters, dancers |
| 6 | 0x020B0CC0 | 0xA600 | versus results (guess for the exact role) |

- 20,724 files; those with names start on 512-byte boundaries. The gaps add up to 6,541,197 bytes: packing files closer is
  the reserve if the redraws outgrow the 2.6 MB. `tools/build.py` turns it on by itself (`ndsimage.rebuild(..., align=4)`).
- **The game depends on neither the 512 alignment, nor where files sit, nor the exact compressed bytes** (verified
  2026-12-23, emulator only): an image with every file compressed again and packed at 4 bytes (`tools/ndsimage.py --align 4
  --out work/packed.nds`, used size 0x77CFD48, 8.6 MB free) passed all of `tools/debug/check.py --rom work/packed.nds`:
  221 scenes, 5 edited saves, 2,078 movie shots.
- ARM9 decompressed: 608,728 bytes. No run of 1,000 or more zero bytes in it, so no obvious cave for code.
- Module params at 0xB64 in the stored ARM9: autoloads 0x020949C0-0x020949D8 loaded from 0x02094320, static BSS up to
  0x020A80A0 (where the overlays start), compressed end 0x020586D0. 12 bytes follow the stored ARM9 (`2106c0de` and two
  offsets), not counted in its size.

## Compression
- **ARM9 and overlays: BLZ** (verified: ndspy decompresses all eight to readable strings).
- **Files whose extension ends in `_` are compressed whole, in one of two formats** (verified: all 20,564 decompress to
  the size their header gives):
  - `1OZL`, u32 unpacked size, u32 packed size, then a raw LZO1X stream: 15,702 files. Needs `pip install python-lzo`.
  - a bare LZ10 stream: 4,862 files. The unpacked size doesn't decide which (guess: whichever was smaller, or a tool change
    during production).
- The other 153 files are raw.
- **The game takes LZO files from another encoder** (verified 2026-12-23): `2d/mv/s00/KNA_01/bg9_s.NCGR_` and `bg13_s.NCGR_`,
  pixels blanked and packed by `lzallright`, patched into their slots with the FAT end adjusted. The tutorial's
  top screen turns flat black (both layers cover it) and the rest runs on. So these are the files the game draws, too.
  LZ10 from another encoder: first game only.
- **The original's encoders** (verified: `tests/test_identity.py` compresses every file, the overlays and the ARM9 again;
  code in `tools/ndsimage.py`):
  - BLZ: greedy from the end backwards, nearest longest match, distance 3-4098, no overlap. All eight come back identical.
    A new size goes into the overlay table (low 24 bits of the entry's last word) or, for the ARM9, into the header and the
    word at 0xB78 of the ARM9.
  - LZ10: greedy, longest match, the **farthest** one of that length, distance 2-4096. 109 files went through the first
    game's tool instead (nearest, distance 4-4096). All 4,862 streams come back identical. Two files,
    `2d/mv/s07/KNC_06/obj_s.NCGR_` and `KNC_08_BD/obj_s.NCGR_`, have leftover bytes behind the stream, which nothing reads.
  - LZO: LZO1X-999 of the standard LZO library at level 9 (verified once with lzo 2.10 built from its C source: all 15,702
    identical). `python-lzo` stops at level 8, also when asked for 9: identical for 14,666 files, 5,285 bytes more in all
    for the other 1,036. The build keeps the stored bytes of a file whose content didn't change, so this never matters
    for untouched files, and edited ones only need a valid stream.

## File types
| Files | What |
|---|---|
| `data/2d/**` `.NCGR_ .NCLR_ .NSCR_ .NCER_ .NANR_` | tiles, palettes, screens, sprite cells, cell animations |
| `data/3d/**` `.ntft_ .ntfp_ .ntfi_` | raw texture pixels, palettes, 4x4 block info; no header |
| `data/3d/mdl/**` `.nsbmd_ .nsbca_ .nsbtp_` | 3D models (dancers, stage map) with their own textures, animations |
| `data/mov/**` `.omv_` | movie scripts, one per shot (`graphics.md`) |
| `data/mov/**` `.oml_` | movie lists: which shots a scene plays |
| `data/menu/*.gui` | menu layouts: control names (`BTN_YES`), picture names, Lua file paths of the editor. No text |
| `data/seq/*.seq_` | beat maps per song and difficulty (e, n, h, x, `coop`) |
| `data/anm/**`, `data/bgm/*` | small tables: curves, music loops |
| `data/sound_data.sdat` (58 MB), `data/sdat/*.sdat` | music and voices: 2,502 stream slots; songs for one-cartridge play |
| `data/rom/*.srl`, `mb_*.txt`, `data/mbicon.*` | Download Play children, their titles and icon |

Folders in `2d/mv` and `mov`: `s00` tutorial, `s01`-`s15` story stages, `sb01`-`sb03` bonus stages, `m01`-`m05` versus-mode
scenes, `cmc`/`cmd` shared pieces, `block` new-area scenes, `clr` stage clear, `rnk` rank-up, `preview` stage previews,
`misc` title, logos, staff roll. Inside a stage: `IN`/`OP` intro, `KNA`-`KND` the scenes between phases (`GD` good, `BD` bad),
`PLA`-`PLD` the top screen during play, `OV` game over, `ED` ending (guess for the last two, from the pictures).

## Download Play children
| File | What | Its data |
|---|---|---|
| `tutorial.srl` | the tutorial | NARC of 547 files at 0x65900 in its decompressed ARM9 |
| `trial.srl` | a trial stage | NARC of 444 files at 0x180880 |
| `btlncchild.srl` | player without a cartridge in versus | no pictures inside; its code names `data/...` files that only the host has, so it should show the host's pictures (guess) |

- Pictures (tiles and textures): `trial` 125 the same as the parent's, 16 changed, 8 new; `tutorial` 189, 9 and 2.
- Each child ends in its own 0x88-byte RSA signature (`ac 01 00`). A DS checks it before it runs a child, so an edited child
  will be refused by unmodified consoles (guess: standard Download Play behaviour, not tested). Decision D9: leave them.
- `tutorial` and `trial` have a banner of their own, in English already (`ELITE BEAT AGENTS`); `btlncchild` has none.

## Leftovers of Elite Beat Agents
The cartridge still holds English menu pictures of the American game (`data/3d/menu/`: "Start New Game", "No saved replay data
found.", `lvsel_eba.gui`). Useful as a model for lettering and wording; most are never loaded.
