# Osu! Tatakae! Ouendan 2 - English patch v{VERSION}

Unofficial English fan translation of **Moero! Nekketsu Rhythm Damashii: Osu! Tatakae! Ouendan 2** (Nintendo DS,
Nintendo / iNiS, 2007). Every story, the tutorial, menus, results, ranks, the sound effects drawn into the pictures,
the wireless screens, the endings and the staff roll are in English. The songs are the original recordings, sung in
Japanese.

## How to patch

You need your own dump of the Japanese game (`.nds`) with exactly this size and these checksums:

{BASE}

1. Open the `.xdelta` file in this zip with an xdelta patcher (Delta Patcher, xdelta UI, or Rom Patcher JS in a browser).
2. Choose your Japanese dump as the original and save the output as a new file.
3. The patched ROM should match:

{PATCHED}

With the xdelta3 command line: `xdelta3 -d -B 134217728 -s original.nds patch.xdelta patched.nds`

## Notes

- Start the patched game from power-on. Don't load savestates made with the Japanese game: they bring its pictures back.
- Saves are the same in both versions: a save of the Japanese game goes on in English.
- Tested in the DeSmuME emulator, with the wireless screens brought up by a debug tool. Not tested on a real console, nor
  with several consoles together.
- The tutorial and the trial stage that the game sends to a second console by DS Download Play are still in Japanese
  there: an edited copy would probably be refused by an unmodified console. The sender's screens are in English.
- Left in Japanese on purpose: the brush logo on the title screen (the game has no official English one), some emblems,
  crests and calligraphy, and marks too small to read in the original.
- The staff's names use the official spelling where one is known, else the usual reading of the Japanese; some may be
  wrong for a person.
- Report bugs at https://github.com/mtlgames/moero-nekketsu-rhythm-damashii-osu-tatakae-ouendan-2-en/issues
- Do not share patched ROMs.

## Credits

Translation, tools and testing: minhnhattonthat, with extensive AI assistance (Claude by Anthropic). Corrections are very
welcome. Fonts: Boogaloo, Mouse Memoirs and Bangers (SIL Open Font License 1.1). Osu! Tatakae! Ouendan 2 is (c) 2007
Nintendo / iNiS; this patch is not affiliated with them.
