"""Pictures whose lettering differs from another state of gfx/letters/: sheets with that state left, the present one right.

  python -X utf8 tools/changed.py FOLDER|REV [PART..] [--each N] [--out work/changed]
  FOLDER = a copy of gfx/letters/; REV = a git revision. PART: only ids with this in them. --each N: every Nth only."""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import gfx
import insert
import letter
from gfx import REPO


def drawn(folder, ids=None):
    letter.LETTERS = Path(folder)
    ops = letter.operations()
    return {i: [op[:5] for op in o] for i, o in ops.items()} if ids is None else letter.edits(ids)[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("other")
    ap.add_argument("part", nargs="*")
    ap.add_argument("--each", type=int, default=1)
    ap.add_argument("--out", type=Path, default=REPO / "work/changed")
    a = ap.parse_args()
    here = letter.LETTERS
    with tempfile.TemporaryDirectory() as tmp:
        other = Path(a.other)
        if not other.is_dir():
            other = Path(tmp)
            for name in subprocess.run(["git", "ls-tree", "--name-only", a.other, "gfx/letters/"], cwd=REPO, text=True, capture_output=True,
                                       check=True).stdout.split():
                data = subprocess.run(["git", "show", f"{a.other}:{name}"], cwd=REPO, capture_output=True, check=True).stdout
                (other / Path(name).name).write_bytes(data)
        was, now = drawn(other), drawn(here)
        ids = [i for i in sorted(now) if now[i] != was.get(i) and (not a.part or any(p in i for p in a.part))][::a.each]
        old, new = drawn(other, set(ids)), drawn(here, set(ids))
    pics = [p for p in gfx.pictures() if p.id in set(ids) and p.copy == "1"]
    tiles = []
    for p in pics:
        _, colours = gfx.decode(p)
        both = [x.px if isinstance(x, insert.Boxes) else x for x in (d.get((p.kind, p.map, p.tiles)) for d in (old, new)) if x is not None]
        if len(both) < 2:
            print(p.id, "is only in one of them, or does not fit")
            continue
        h, w = max(x.shape[0] for x in both), max(x.shape[1] for x in both)
        sheets = []
        for x in both:
            im = Image.new("RGB", (w, h), (110, 130, 160))
            part = Image.fromarray(colours[x], "RGBA")
            im.paste(part, (0, 0), part)
            sheets.append(im)
        differ = (np.array(sheets[0]) != np.array(sheets[1])).any(-1)
        if not differ.any():
            continue
        ys, xs = np.nonzero(differ)  # only the part around the change
        box = (max(xs.min() - 24, 0), max(ys.min() - 24, 0), min(xs.max() + 25, w), min(ys.max() + 25, h))
        cw, ch = box[2] - box[0], box[3] - box[1]
        tile = Image.new("RGB", (max(cw * 4 + 6, 150), ch * 2 + 14))
        for k, im in enumerate(sheets):
            tile.paste(im.crop(box).resize((cw * 2, ch * 2), 0), (k * (cw * 2 + 4), 12))
        ImageDraw.Draw(tile).text((0, 0), p.id.removeprefix("2d/mv/").rsplit(".", 1)[0], fill="yellow")
        tiles.append(tile)
    a.out.mkdir(parents=True, exist_ok=True)
    for p in a.out.glob("changed_*.png"):
        p.unlink()
    page, x, y, high, n = Image.new("RGB", (1500, 1500)), 0, 0, 0, 0
    for i, t in enumerate(tiles):
        if x + t.width > 1500 and x:
            x, y, high = 0, y + high + 6, 0
        if y + t.height > 1500 and y:
            page.save(a.out / f"changed_{n:02}.png")
            page, x, y, high, n = Image.new("RGB", (1500, 1500)), 0, 0, 0, n + 1
        page.paste(t, (x, y))
        x, high = x + t.width + 10, max(high, t.height)
    if tiles:
        page.save(a.out / f"changed_{n:02}.png")
    print(f"{len(tiles)} changed pictures on {n + 1 if tiles else 0} sheets in {a.out}")


if __name__ == "__main__":
    sys.exit(main())
