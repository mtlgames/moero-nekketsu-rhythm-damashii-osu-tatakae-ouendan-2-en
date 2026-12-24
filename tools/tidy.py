"""Bubble text that touches its outline, and specks of the old lettering left in the white: finds both and repairs them.

  python -X utf8 tools/tidy.py [PART..]          list what it would change (only pictures with one of these in their id)
  python -X utf8 tools/tidy.py [PART..] --write  and change gfx/letters/*.tsv

A text without an outline of its own, straight, on one plain colour (its bubble), should have a free pixel all round. The
rectangle moves by up to 4 pixels, the least that gives the most room; where that isn't enough the type gets one size
smaller, never below 12 (for `narrow` 14). A speck is a dot of up to 12 pixels standing alone in the bubble that belonged to a letter of
the original: a `fill` covers it. Look at the result afterwards (tools/review.py pictures)."""
import argparse
import collections
import re
import sys

import numpy as np

import gfx
import insert
import letter
from letter import LETTERS

REACH = 4
SMALLEST = {"bubble": 12, "narrow": 14}
FLOOR = 11  # decision D13: dialogue and captions are never smaller; signs that are, D14: script/small_text.tsv


def parts(mask):
    """[(rows, columns)] of the connected parts of a mask, corners count."""
    todo, out = set(map(tuple, np.argwhere(mask).tolist())), []
    while todo:
        part = [todo.pop()]
        for y, x in part:
            for q in ((y + a, x + b) for a in (-1, 0, 1) for b in (-1, 0, 1)):
                if q in todo:
                    todo.remove(q)
                    part.append(q)
        out.append(tuple(np.array(part).T))
    return out


def room(ink, blocked):
    """Free pixels between the ink and anything in its way: 0 = they touch, at most 2."""
    for gap in range(3):
        grown = np.zeros_like(blocked)
        y, x = np.nonzero(ink)
        for a in range(-gap - 1, gap + 2):
            for b in range(-gap - 1, gap + 2):
                grown[np.clip(y + a, 0, ink.shape[0] - 1), np.clip(x + b, 0, ink.shape[1] - 1)] = True
        if (grown & blocked).any():
            return gap
    return 2


def drawn_size(op):
    """The size _draw_text settles on: the largest that fits."""
    from PIL import Image
    name, _, rest = op.style.partition(":")
    size, _, more = rest.partition(":")
    low, _, high = (size or letter.STYLES[name].size).partition("-")
    for n in range(int(high or low), int(low) - 1, -1):
        try:
            letter._text(Image.new("RGBA", (op.where[0] + op.where[2] + 8, op.where[1] + op.where[3] + 8)), op._replace(style=f"{name}:{n}:{more}"))
            return n
        except gfx.DoesNotFit:
            pass
    return None


def small():
    """{(picture, text): size} of every text drawn under FLOOR pixels."""
    out = {}
    for op in (op for ops in letter.operations().values() for op in ops if op.op == "text"):
        name, _, rest = op.style.partition(":")
        if int((rest.partition(":")[0] or letter.STYLES[name].size).partition("-")[0]) < FLOOR:  # else it can't be
            size = drawn_size(op) or 0
            if size < FLOOR:
                out[op.id, op.text] = min(size, out.get((op.id, op.text), FLOOR))
    return out


def look(job):
    """[(file:line, new where or None, new style or None, [specks to fill])] for the texts of one picture."""
    from PIL import Image
    pic, ops = job
    texts = [op for op in ops if op.op == "text"]
    if pic.kind not in ("screen", "cells") or not texts:
        return []
    bare = letter.letter(pic, [op for op in ops if op.op != "text"])
    px, colours = gfx.decode(pic)
    bare = colours[bare.px if isinstance(bare, insert.Boxes) else bare]
    before = np.zeros_like(bare)  # cells rebuilt from boxes may stand on a larger sheet
    before[:px.shape[0], :px.shape[1]] = colours[px]
    h, w = bare.shape[:2]
    out, done = [], np.zeros((h, w), bool)
    for op in texts:
        name, *more = op.style.split(":")
        more += [""] * 6
        if name not in SMALLEST or more[2] or more[5]:
            continue

        def ink_of(o):
            sheet = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            letter._text(sheet, o)
            return np.array(sheet)[..., 3] >= 96

        ink = ink_of(op)
        under = bare[ink]
        if not len(under):
            continue
        shades, counts = np.unique(under, axis=0, return_counts=True)
        plain = shades[counts.argmax()]
        if counts.max() < 0.9 * len(under) or plain[3] == 0:
            continue
        off = (np.abs(bare.astype(int) - plain).sum(-1) > 0)
        x, y, tw, th = op.where
        near = np.zeros_like(off)
        near[max(y - 3, 0):y + th + 3, max(x - 3, 0):x + tw + 3] = True
        fills = []
        for rows, cols in parts(off & near):
            alone = not (off[max(rows.min() - 1, 0):rows.max() + 2, max(cols.min() - 1, 0):cols.max() + 2].sum() > len(rows))
            if len(rows) > 12 or not alone or done[rows, cols].any() or bare[rows, cols, 3].min() == 0:
                continue
            y0, y1, x0, x1 = rows.min(), rows.max(), cols.min(), cols.max()
            if y0 == 0 or x0 == 0 or y1 == h - 1 or x1 == w - 1:
                continue
            ring = before[y0 - 1:y1 + 2, x0 - 1:x1 + 2]  # of the original: a letter went on from here, or the art is a dot too
            if (np.abs(ring.astype(int) - plain).sum(-1) > 0).sum() <= len(rows):
                continue
            done[rows, cols] = True
            off[rows, cols] = False
            fills.append((int(x0), int(y0), int(x1 - x0 + 1), int(y1 - y0 + 1), "#%02x%02x%02x" % tuple(plain[:3])))
        # what else is drawn stands in the way too
        way = off.copy()
        for other in texts:
            if other is not op:
                way |= ink_of(other)
        way[[0, -1]] = way[:, [0, -1]] = True
        have = room(ink, way)
        best = (have, 0, None, None)
        size = drawn_size(op)
        low = int((more[0] or letter.STYLES[name].size).partition("-")[0])
        if have == 0:
            for n in (size, size - 1):
                if n < size and (n < SMALLEST[name] or best[0] >= 1):
                    break
                style = op.style if n == size else ":".join([name, f"{min(low, n)}-{n}" if low < n else str(n), *more[1:6]]).rstrip(":")
                for d in sorted(((a, b) for a in range(-REACH, REACH + 1) for b in range(-REACH, REACH + 1)), key=lambda d: abs(d[0]) + abs(d[1])):
                    if not (0 <= x + d[0] and x + d[0] + tw <= w and 0 <= y + d[1] and y + d[1] + th <= h):
                        continue
                    new = op._replace(where=(x + d[0], y + d[1], tw, th), style=style)
                    ink2 = ink_of(new)
                    if (off & ink2).any():
                        continue
                    r = room(ink2, way)
                    if r > best[0]:
                        best = (r, abs(d[0]) + abs(d[1]), new.where, style)
                    if r == 2:
                        break
        if fills or best[2]:
            out.append((op.line, best[2], best[3] if best[3] != op.style else None, fills, have, best[0]))
        elif have == 0:
            out.append((op.line, None, None, [], 0, 0))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("part", nargs="*")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    ops = letter.operations()
    jobs = [(p, ops[p.id]) for p in gfx.pictures() if p.copy == "1" and p.id in ops and (not a.part or any(s in p.id for s in a.part))]
    found = [r for rows in (gfx.for_all(look, jobs) if len(jobs) > 60 else map(look, jobs)) for r in rows]
    tally, edits = collections.Counter(), collections.defaultdict(dict)
    for line, where, style, fills, had, got in found:
        name, _, n = line.partition(":")
        edits[name][int(n)] = where, style, fills
        tally["touching, moved"] += bool(where) and not style
        tally["touching, smaller"] += bool(style)
        tally["touching, no better place"] += had == 0 and not where
        tally["specks"] += len(fills)
        print(line, "->", where or "", style or "", fills or "", f"room {had} -> {got}")
    print(dict(tally))
    for name, changes in edits.items() if a.write else ():
        path = LETTERS / name
        out = []
        for n, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
            if n in changes:
                where, style, fills = changes[n]
                cols = line.split("\t")
                out += [f"{cols[0]}\tfill\t{x},{y},{w},{h}\t{c}\t-" for x, y, w, h, c in fills]
                cols[2] = ",".join(map(str, where)) if where else cols[2]
                cols[3] = style or cols[3]
                line = "\t".join(cols)
            out.append(line)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
