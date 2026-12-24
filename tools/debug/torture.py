"""Every printable ASCII character of the three lettering fonts, drawn in the game: run it after a change of font or size.

  python -X utf8 tools/debug/torture.py      builds build/torture.nds, shows a caption panel filled with the characters,
                                             writes work/qa/torture/torture.png (3x). Look at it.
"""
import pathlib
import subprocess
import sys

from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import build  # noqa: E402
import insert  # noqa: E402
import letter  # noqa: E402

ROOT = HERE.parent.parent
OUT, ROM = ROOT / "work/qa/torture", ROOT / "build/torture.nds"
PICTURE, SHOT = "2d/mv/s01/KNC_01/bg2_s.screen", "s01/KNC_01"  # a big speech bubble, filled white here
PANEL, AT = (0, 8, 160, 136), (42, 27, 160, 136)  # the part of the picture that is on screen, and where
WIDE = PANEL[2] - 8
CHARS = "".join(map(chr, range(0x21, 0x7F)))


def lines(style, per_line):
    return f"{style}\t" + "\\n".join(CHARS[i:i + per_line] for i in range(0, len(CHARS), per_line))


# (style, characters a line, height) of the blocks on each shot
SHEETS = [[("bubble:11", 24, 56), ("bubble:13", 20, 80)], [("narrow:14", 24, 60), ("narrow:16", 24, 76)],
          [("bubble:16", 16, 136)], [("sfx:18", 16, 136)]]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    letter.LETTERS = OUT
    orig = build.ROM.read_bytes()
    shots = []
    for i, blocks in enumerate(SHEETS):
        rows, top = [f"{PICTURE}\tfill\t{','.join(map(str, PANEL))}\t#ffffff\t-"], PANEL[1]
        for style, per_line, high in blocks:
            rows.append(f"{PICTURE}\ttext\t{PANEL[0] + 4},{top},{WIDE},{high}\t{lines(style, per_line)}")
            top += high
        (OUT / "torture.tsv").write_text("id\top\twhere\tstyle\ttext\n" + "\n".join(rows) + "\n", encoding="utf-8", newline="\n")
        ROM.write_bytes(build.build(orig, insert.changed_files()))
        out = OUT / str(i)
        r = subprocess.run([sys.executable, "-X", "utf8", str(HERE / "view.py"), SHOT, "--rom", str(ROM), "--hold", "160", "--every", "160",
                            "--out", str(out), "--jobs", "1"], cwd=ROOT)
        if r.returncode:
            return 1
        x, y, w, h = AT
        shots.append(Image.open(next(out.rglob("v_*_00160.png"))).convert("RGB").crop((x, y, x + w, y + h)))
    sheet = Image.new("RGB", (sum(s.width + 4 for s in shots), shots[0].height), (255, 0, 255))
    for i, s in enumerate(shots):
        sheet.paste(s, (i * (s.width + 4), 0))
    sheet.resize((sheet.width * 3, sheet.height * 3), 0).save(OUT / "torture.png")
    print(OUT / "torture.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
