"""Pack the pictures of the graphics survey into numbered contact sheets for a graphics-text review.

  python -X utf8 tools/survey_sheets.py [--out work/gfx/sheets] [--size 1620] [--only list.txt]

Pictures: one per group of work/gfx/groups.tsv (`survey_groups.py`), then those of the two Download Play children
(work/gfx/nested/) that the main game doesn't have. Each is cropped to its opaque pixels and drawn 1:1 (halved only
when wider or taller than the sheet) with its number in yellow above it.
sheets.tsv lists: sheet, number, picture shown, render it stands for (paths under work/gfx), crop box (x y w h), place on
the sheet (x y w h).
"""
import argparse
import re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parent.parent
GFX = REPO / "work/gfx"
LABEL = 11
SCENE = re.compile(r"(nested/\w+|survey/2d/mv/\w+|survey/\w+)")


def table(path):
    return [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines()[1:]]


def pictures():
    """[(picture to show, render it stands for)], paths under work/gfx."""
    shown = [(f"survey/{r[0]}", f"survey/{r[1]}") for r in table(GFX / "groups.tsv")]
    seen = {r[4] for r in table(GFX / "survey/index.tsv")}
    for child in ("trial", "tutorial"):
        for r in table(GFX / "nested" / child / "index.tsv"):
            if r[5] == "" and r[4] not in seen:
                seen.add(r[4])
                shown.append((f"nested/{child}/{r[0]}",) * 2)
    return shown


def measure(name):
    return Image.open(GFX / name).convert("RGBA").getchannel("A").getbbox()


def draw_sheet(job):
    path, size, items = job
    sheet = Image.new("RGB", (size, size), (70, 80, 110))
    draw = ImageDraw.Draw(sheet)
    for num, name, box, dims, x, y in items:
        im = Image.open(GFX / name).convert("RGBA").crop(box)
        if im.size != dims:
            im = im.resize(dims)
        draw.text((x + 1, y), str(num), fill=(255, 255, 0))
        sheet.paste(im, (x, y + LABEL), im)
    sheet.save(path, compress_level=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=GFX / "sheets")
    ap.add_argument("--size", type=int, default=1620, help="1620 = six full screens across and down")
    ap.add_argument("--only", type=Path, help="file with the renders to pack (paths under work/gfx), one per line")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    size, todo = a.size, pictures()
    if a.only:
        only = set(a.only.read_text(encoding="utf-8").split("\n"))
        todo = [p for p in todo if p[1] in only]
    with ProcessPoolExecutor(4) as pool:
        boxes = list(pool.map(measure, [p[0] for p in todo], chunksize=64))
        # Tall pictures first within a stage (2d/mv/s01) or folder: neighbours of one height waste the least room.
        order = sorted(zip(todo, boxes), key=lambda p: (SCENE.match(p[0][1])[0], p[1][1] - p[1][3]))
        todo, boxes = [p[0] for p in order], [p[1] for p in order]
        listing, sheets = [], [[]]
        x = y = shelf = 0
        for i, ((name, render), box) in enumerate(zip(todo, boxes)):
            w, h = box[2] - box[0], box[3] - box[1]
            listing_box = f"{box[0]} {box[1]} {w} {h}"
            while w > size or h > size - LABEL:
                w, h = max(w // 2, 1), max(h // 2, 1)
            cell_w = max(w, 26) + 4
            if x + cell_w > size:
                x, y, shelf = 0, y + shelf, 0
            if y + LABEL + h > size:
                sheets.append([])
                x = y = shelf = 0
            sheets[-1].append((i, name, box, (w, h), x, y))
            listing.append(f"{len(sheets) - 1}\t{i}\t{name}\t{render}\t{listing_box}\t{x} {y + LABEL} {w} {h}")
            x, shelf = x + cell_w, max(shelf, LABEL + h + 3)
        list(pool.map(draw_sheet, [(a.out / f"s{n:03d}.png", size, s) for n, s in enumerate(sheets)]))
    (a.out / "sheets.tsv").write_text("sheet\tnum\tshown\trender\tbox\tplace\n"+ "\n".join(listing) + "\n",
                                      encoding="utf-8", newline="\n")
    print(f"{len(todo)} pictures on {len(sheets)} sheets -> {a.out}")


if __name__ == "__main__":
    main()
