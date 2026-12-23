"""Merge the graphics-survey transcriptions into the committed inventory script/graphics.tsv.

  python -X utf8 tools/survey_merge.py [--force]

Reads work/gfx/survey_text/*.tsv (number, kind, text, notes; for a texture inside a 3D model the picture's path under
work/gfx/models instead of a number) and the listings that give each number its picture. One row per picture that shows
Japanese:

  id      the render's name without `.png`; `~2` = the same screen with other tiles or another palette
  kind    bubble, sfx, sign, label, system, unclear
  tiles   every tile, texture or model file that holds these pixels (identical copies included): all need the redraw.
          Model textures: `file:texture`. Pictures only a Download Play child has: `rom/<child>.srl:file`.
  used    yes, or `no` when nothing names any of the files (tools/loadable.py)
  jp      the text as drawn: `/` line break, ` | ` between separate texts
  notes   what a redraw needs to know
Refuses to overwrite the inventory without --force: it is edited by hand after the survey.
"""
import argparse
import collections
import sys
from pathlib import Path

import loadable

REPO = Path(__file__).resolve().parent.parent
GFX = REPO / "work/gfx"
OUT = REPO / "script/graphics.tsv"

# Listed by reviewers, but nothing to redraw: the nickname font, and two banks whose tile files are not on the cartridge
# (drawn here with another file's tiles; nothing names them either).
DROP = {"2d/font10x11.screen", "3d/menu/font10x11.tex", "2d/menu/record_btn.cells", "2d/menu/record_icon.cells"}


def table(path):
    return [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines() if line]


def tile_file(row):
    """The tile or texture file of one index row, relative to data/."""
    png, kind, files = row[0], row[1], row[2].split(" ")
    if kind in ("tex", "sheet"):
        return png.rsplit("/", 1)[0] + "/" + files[0]
    return "2d/" + files[1] if files[1].startswith("mv/") else png.rsplit("/", 1)[0] + "/" + files[1]


def tiles_by_render():
    """{path under work/gfx: the tile files that hold the picture}, over a group's members and their duplicates."""
    out = {}
    index = {r[0]: r for r in table(GFX / "survey/index.tsv")[1:]}
    copies = collections.defaultdict(set)
    for r in index.values():
        if r[4]:
            copies[r[4]].add(tile_file(r))
    for shown, render, _, _, others in table(GFX / "groups.tsv")[1:]:
        members = [render] + (others.split("|") if others != "-" else [])
        out["survey/" + render] = sorted(set().union(*(copies[index[m][4]] for m in members)))
    children = [(c, r) for c in ("trial", "tutorial") for r in table(GFX / "nested" / c / "index.tsv")[1:]]
    same = collections.defaultdict(set)
    for child, r in children:
        same[r[4]].add(f"rom/{child}.srl:{tile_file(r)}")
    for child, r in children:
        out[f"nested/{child}/{r[0]}"] = sorted(same[r[4]])
    for r in table(GFX / "models/index.tsv")[1:]:
        out["models/" + r[0]] = [m.replace(":", ".nsbmd_:") for m in r[3].split(" ")]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if OUT.exists() and not a.force:
        print(f"{OUT} exists: --force overwrites it")
        return 1
    render = {r[1]: r[3] for r in table(GFX / "sheets/sheets.tsv")[1:]}
    tiles, unnamed = tiles_by_render(), set(loadable.unnamed())
    rows, bad = {}, []
    for f in sorted((GFX / "survey_text").glob("*.tsv")):
        for r in table(f):
            name = render.get(r[0], "models/" + r[0])
            if len(r) != 4 or name not in tiles or not all(c.strip() for c in r):
                bad.append(f"{f.name}: {r}")
                continue
            key = name.removeprefix("survey/").removeprefix("models/").removesuffix(".png")
            if key in DROP:
                continue
            if key in rows:
                bad.append(f"{f.name}: {key} listed twice")
            used = "no" if all(t.split(":")[0] in unnamed for t in tiles[name]) else "yes"
            rows[key] = (key, r[1], " ".join(tiles[name]), used, r[2], r[3])
    OUT.parent.mkdir(exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as out:
        out.write("id\tkind\ttiles\tused\tjp\tnotes\n")
        out.writelines("\t".join(rows[k]) + "\n" for k in sorted(rows))
    files = {t for r in rows.values() if r[3] == "yes" for t in r[2].split(" ")}
    print(f"{len(rows)} pictures {dict(collections.Counter(r[1] for r in rows.values()))}; "
          f"{sum(r[3] == 'no' for r in rows.values())} unused; {len(files)} files to redraw")
    print("\n".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
