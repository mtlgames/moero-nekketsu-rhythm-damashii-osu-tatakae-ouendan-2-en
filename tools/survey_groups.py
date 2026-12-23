"""Choose which renders of `nitro.py render` a graphics-text reviewer must see.

  python -X utf8 tools/survey_groups.py        (work/gfx/survey -> work/gfx/groups.tsv, work/gfx/survey/grey/)

Renders with the same map and tiles (only the palette differs) become one group, shown by its most colourful member.
A group whose pixels use many colour indices but show few colours (black, a fade, a wrong palette) is drawn again in
false colours under grey/, and that picture is shown instead: text could hide in it.
groups.tsv: picture to show, render it stands for, colour entropy, index entropy, other members (`|` between them).
"""
import collections
import hashlib
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.append(str(Path(__file__).resolve().parent))
import nitro

REPO = Path(__file__).resolve().parent.parent
DATA, OUT = REPO / "work/unpacked/data", REPO / "work/gfx/survey"
INDEX_PAL = np.stack([np.arange(4096) & 255, np.arange(4096) >> 8, np.zeros(4096, int)], 1).astype(np.uint8)


def source_paths(row):
    """The files of one index row (map or cells, tiles, palette) relative to data/."""
    folder = row[0].rsplit("/", 1)[0]
    return ["2d/" + n if n.startswith("mv/") else folder + "/" + n for n in row[2].split(" ")]


def entropy(values):
    n = np.bincount(np.unique(values, return_inverse=True)[1])
    p = n / n.sum()
    return float(-(p * np.log2(p)).sum())


def colour_stat(png):
    im = np.asarray(Image.open(OUT / png)).astype(np.uint32)
    px = im[im[..., 3] > 0]
    return png, entropy(px[:, 0] << 16 | px[:, 1] << 8 | px[:, 2])


def index_twin(row):
    """Entropy of the colour indices of a screen or cell bank; writes grey/<png> if the palette hides most of it."""
    kind, (first, tiles) = row[1], source_paths(row)[:2]
    tl, bpp, mapping, _ = nitro.load_ncgr(DATA / tiles)
    if kind == "screen":
        im = nitro.render_nscr(DATA / first, tl, bpp, INDEX_PAL)
    else:
        ims = [nitro.render_cell(c, tl, 0xFF if mapping == 0 else mapping >> 20, INDEX_PAL)
               for c in nitro.read_cells(DATA / first)[0]]
        im = nitro.grid([i for i in ims if i])
    a = np.asarray(im).astype(np.uint32)
    on = a[..., 3] > 0
    idx = a[..., 0] | a[..., 1] << 8
    e = entropy(idx[on])
    # Spread the indices in use evenly over a dark-to-light ramp, tinted so that neighbours stay apart.
    rank = np.zeros(4096, np.uint32)
    used = np.unique(idx[on])
    rank[used] = np.linspace(20, 255, len(used)).astype(np.uint32)
    out = np.zeros(a.shape, np.uint8)
    out[..., 0], out[..., 1], out[..., 2], out[..., 3] = rank[idx], rank[idx], (rank[idx] * 7) % 256, on * 255
    path = OUT / "grey" / row[0]
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out, "RGBA").save(path, compress_level=1)
    return row[0], e


def main():
    rows = [line.split("\t") for line in (OUT / "index.tsv").read_text(encoding="utf-8").splitlines()[1:]]
    rows = {r[0]: r for r in rows if r[5] == ""}
    sha = {}

    def digest(p):
        if p not in sha:
            sha[p] = hashlib.sha1((DATA / p).read_bytes()).hexdigest()
        return sha[p]

    groups = collections.defaultdict(list)
    for r in rows.values():
        files = source_paths(r)[:1 if r[1] in ("sheet", "tex") else 2]
        groups[(r[1],) + tuple(map(digest, files))].append(r[0])
    with ProcessPoolExecutor(4) as pool:
        colour = dict(pool.map(colour_stat, rows, chunksize=64))
        for g in groups.values():
            g.sort(key=lambda n: (-colour[n], n))
        suspects = [rows[g[0]] for g in groups.values() if colour[g[0]] < 2 and rows[g[0]][1] in ("screen", "cells")]
        index = dict(pool.map(index_twin, suspects, chunksize=16))
    shown, grey = [], 0
    for g in sorted(groups.values(), key=lambda g: g[0]):
        e = index.get(g[0])
        hidden = e is not None and e > colour[g[0]] + 0.7
        grey += hidden
        shown.append(("grey/" if hidden else "") + g[0] + f"\t{g[0]}\t{colour[g[0]]:.2f}\t"
                     + ("-" if e is None else f"{e:.2f}") + "\t" + ("|".join(g[1:]) or "-"))
    (REPO / "work/gfx/groups.tsv").write_text("show\trender\tcolours\tindices\tothers\n" + "\n".join(shown) + "\n",
                                             encoding="utf-8", newline="\n")
    print(f"{len(rows)} renders, {len(groups)} groups, {len(suspects)} checked for hidden pixels, {grey} shown in grey")


if __name__ == "__main__":
    main()
