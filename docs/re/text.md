# Text strings

The game has almost no text strings: dialogue, menus, messages, song titles and credits are drawn as graphics
(`graphics.md`). Verified by scanning the decompressed ARM9, ARM7, seven overlays, the three Download Play children and every
unpacked file that is not graphics, sound or a beat map for runs of five or more characters of Shift-JIS or UTF-16 with at
least four kana: outside the places below, every hit is a number table.

| Where | Encoding | Text | Reached by | Limit |
|---|---|---|---|---|
| ROM banner (header 0x68 -> 0x118400, version 1), six languages at +0x240, 0x100 bytes each | UTF-16LE, NUL-padded, LF | もえろ！ / ねっけつリズムだましい / Nintendo (the same in all six) | fixed offsets | 127 characters |
| `data/rom/mb_tut_ttl.txt` | UTF-16LE with BOM, no NUL | もえろねっけつリズムだましい/こころえ | file name in overlay 2, 0x020AD420 | 48 characters (guess) |
| `data/rom/mb_tut_dsc.txt` | same, CR LF | かわらでおうえんれんしゅう / おうえんのこころえをまなぶべし! | overlay 2, 0x020AD424 | 96 characters (guess) |
| `data/rom/mb_tri_ttl.txt` | same | もえろねっけつリズムだましい/おためし | overlay 2, 0x020AD434 | 48 |
| `data/rom/mb_tri_dsc.txt` | same, CR LF | たすけをもとめるひとびとを / ためしにおうえんしてみるべし! | overlay 2, 0x020AD438 | 96 |
| `data/rom/mb_btl_ttl.txt` | same | もえろねっけつリズムだましい/たいせん | overlay 3, 0x020A8AE4 | 48 |
| `data/rom/mb_btl_dsc.txt` | same, CR LF | チームにわかれておうえんがっせん / おうえんのうでをきそうべし! | overlay 3, 0x020A8AE8 | 96 |

- The `/` in the three titles is part of the text, not a line break. The files are titles and descriptions another DS shows
  in its Download Play list. The limits are the code's (verified: 0x02034B5C reads a title, 0x02034B7C a description, both
  through 0x02034AA0, which skips the byte order mark, copies at most 48 or 96 characters and adds a NUL). The files can
  grow up to that; anything longer is cut off.
- Out of the ROM and back: `tools/romtext.py`, texts in `script/strings.tsv` (verified by `tests/test_extract.py`, which also
  scans all code and all files but pictures, models, sound and the Download Play children for runs of five kana: none).
- The banner's CRC16 (banner +2, over 0x20-0x83F) must be updated with the text.
- No script, no text engine, no control codes, no pointer tables for text: the picture inventory replaces them.
- Debug formats in the ARM9 (`FRAME:%07d,TIME:%06d/%06d`, `HP:%06x/%06x SH:%05x/%05x`, `BGM:%d`, `DBG:%d`) are already English.

## The one font
`data/2d/font10x11.*` and `data/3d/menu/font10x11.ntft_`: the DS firmware's nickname characters, for players' names in wireless
play (guess: as in the first game, where it was read cell by cell). It has the Latin letters, so it needs no change.

## Free space
See `files.md`, Layout.
