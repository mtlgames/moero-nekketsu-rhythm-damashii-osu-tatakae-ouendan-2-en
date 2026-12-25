# Bugs

`- [x] (fixed)` once re-checked on a newer build, `- [x] (waived)` with the reason after `=>`.

## 2026-12-25 agent playtest - rc.nds sha1 dc0b5ee4d064

Seven playtesters: all 15 stages, the finale's two parts, the 3 bonus stages, the tutorial, the menus, both endings with the
staff roll. No freeze, no blocker. Evidence: `work/playtest/s_<stage>/` and `menus/` (`report.md`, `NNNN.png|.sheetK.png`).

### Fixed
- [x] (fixed) s_OS15A step 0008 - the white "now saving" screen between the finale's part 1 and its results was Japanese: `2d/bg/saving_w.screen` was listed as unused - "セーブ中…" => lettered "Saving..."

### Waived
- [x] (waived) s_OS09 step 0002 - the Santa's sign in the KERPLOP panel is Japanese (`s09/OP_03_04/bg2_s`) => characters about 4 pixels high in a 15x11 box, unreadable in the original too; no English fits (D10, `script/keep_jp.txt`)
- [x] (waived) menus step 0037 - the spin wheel in the faded art behind "Cheer Practice" reads 応援団 => the squad's crest (D10, `script/keep_parts.tsv`)
- [x] (waived) s_OS02 step 0011 - the third result thumbnail keeps the small "ワー ワー" of its scene => the game shrinks the drawn scene to 48 pixels; the letters are a few dots
- [x] (waived) s_OS02 step 0005 - two tiny characters on the ticket in Kaoruko's hand => too small to read (D10)
- [x] (waived) s_OS07 step 0006 - kana under the children's drawings on the bedroom wall => a few pixels high, unreadable in the original (D10)
- [x] (waived) s_OS12 step 0002 - small lines on the arena's notice board => background scribble too small to read (D10)
- [x] (waived) s_OS13 step 0003 - a thin hand-drawn mark beside the falling bolt => part of the drawing; no line of the inventory stands there
- [x] (waived) s_OS01 step 0001 - a dark stroke between "APPLICATION" and "FORM" => the pen that lies across the form; the word stands where the original's second line stood
- [x] (waived) s_OS01 step 0001 - the job-exam bubble covers the B of "Brochure" => the bubble comes up over that label in the original too (D17)
- [x] (waived) s_OS02 step 0005 - the big lullaby lyric is cut at the top and Yuria's head hides the foot of the last line => the original's lyric stands there the same way (D17, D22)
- [x] (waived) s_OS03 step 0004, 0005, 0007 - the score counter lies over the end of "GWOOOH" and the start of "G-Goro-san!?" => the game's own counter over the shot, over the original's lettering too
- [x] (waived) s_OS03 step 0008, s_OSB02 step 0003 - "Rooound..." and "Aliens...?" are small in large bubbles => at the 11-pixel floor, the sprites under them are only that big
- [x] (waived) s_OS14 step 0002 - the typed novel line is condensed and small => one long line in one strip, at the 11-pixel floor
- [x] (waived) s_OS04 step 0006 - small "The undefeated..." / "...CHAMPION!!" in large bubbles => at the 11-pixel floor, limited by the sprites
- [x] (waived) s_OS02 step 0000 - the choir president's seven dense lines => the original's panel is as dense; at the 11-pixel floor, and it stays about 8 seconds
- [x] (waived) s_OS04 step 0001 - "Lose more than you win next time and BAWK! BAWK!!" does not spell out the threat => the original breaks off into chicken noises at the same point
- [x] (waived) s_OS11 step 0001 - "Yes, yes" is cramped, with white patches and a dot => a small side mutter drawn over the counter's art; reads at 1x
- [x] (waived) s_OS03 step 0001 - the name caption and "Sigh..." stand close together => they are the original's places; the caption has its own box
- [x] (waived) s_OS06 step 0002-0007, s_OS08 step 0002, s_OSB01 step 0001 - a one-pixel hole in a white halo under some apostrophes and hyphens lets the art show as a dot => visible only zoomed in; closing it changes every outlined picture
- [x] (waived) s_OS10 step 0001 - "C" and "l" run together on the small sign "Clippers Only" => 9-pixel sign lettering; the barber's shop is clear from the scene
- [x] (waived) s_OSB01 step 0003 - "Masashi..." is turned sideways in a tall narrow bubble => a name in a 20-pixel column; turned is the only way it fits whole
- [x] (waived) s_OS12 step 0010 - "Japan. Mana Shiratori!" reads as a fragment => the game's own English rink announcement, not ours
- [x] (waived) s_OS15A step 0021 - some staff names are set smaller than others => longer names in the same width; all readable
