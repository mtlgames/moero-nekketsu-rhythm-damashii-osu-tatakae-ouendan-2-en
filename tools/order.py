"""In which order does the player read the bubbles of a movie shot (decision D15)?

  python -X utf8 tools/order.py              the check: sentences cut in two that read backwards, and texts that jump from
                                             one bubble to another; exit 1 if there are any (tests/test_order.py runs it)
  python -X utf8 tools/order.py list [PART..]   what stands on each screen together, in reading order, with the frame each
                                             text comes up: to read through after a change

Places and times come from the movie scripts (tools/omv.py) and the boxes in gfx/letters/; nothing is drawn or played. A
sentence counts as cut in two when one text ends open ("...", a comma, no stop) and another goes on ("..." or a small letter
first). Sentences cut without such marks are only in the list. Two texts come up together when less than LATE frames lie
between them. Shouts and noises (`sfx` styles) are left out."""
import collections
import re
import sys

import numpy as np

import gfx
import insert
import letter
import omv
from offscreen import HIGH, ROLL, WIDE, animations, shown, top

LATE, JUMP = 20, 40  # frames; pixels
POEMS = r"/OV_0[34]$"  # set word by word (decision D16)
NO_HALF = r"^(O|OU|Ou)\.\.\.$|\(\d+\)"  # the shout "O... SU!" moves from cheerer to cheerer; name captions
OK = {  # {(shot, first text, second text): why it may stand like this}
    ("s12/OP_07_08", "Rina...", "because of what I said"): "the next panel, after the sentence is over",
    ("s14/OP_01_02", "I can't write......", "by Christine Kamogawa"): "a title page in the panel before",
    ("s14/OP_01_02", "Not one more line...", "by Christine Kamogawa"): "a title page in the panel before",
}
Text = collections.namedtuple("Text", "words start end screen box id")


def spans(keys, end):
    """[(value.., from, to)] of a number track."""
    return [(*k[1:], k[0], u) for k, u in zip(keys, [k[0] for k in keys[1:]] + [end]) if u > k[0]]


def rest(keys, start, end):
    """Where a track stands longest between two frames."""
    best = max(spans(keys or [(0, 0, 0)], end), key=lambda k: min(k[-1], end) - max(k[-2], start))
    return best[:2]


def appearances():
    """{(map file, tiles file): [(shot, screen, cell or None, x, y, from, to)]}, names in small letters."""
    out = collections.defaultdict(list)
    for s in omv.shots(english=True).values():
        if s.name == ROLL:
            continue
        for y in s.layers:
            for m, a, b in shown(y.maps, s.length):
                for t, c, d in shown(y.tiles, s.length):
                    for v, e, f in spans(y.numbers[0] or [(0, 1)], s.length):
                        lo, hi = max(a, c, e), min(b, d, f)
                        if v & 1 and hi > lo:
                            right, up = rest(y.scroll, lo, hi)
                            out[f"2d/{m}.nscr_".lower(), f"2d/{t}.ncgr_".lower()].append(
                                (s.name, y.screen, None, right, -up, lo, hi))
        for p in s.sprites:
            if p.type > 1 or not p.cells:
                continue
            for v, t, u in spans(p.tracks[1] or [(0, 1)], s.length):
                for n, t1, u1 in spans(p.tracks[0] or [(0, 0)], s.length):
                    lo, hi = max(t, t1), min(u, u1)
                    if not v & 1 or hi <= lo:
                        continue
                    cells = animations(f"2d/{p.names[0]}.NANR_").get(n & 0xFF, ()) if p.type else (n & 0xFF,)
                    x, y = rest(p.tracks[2], lo, hi)
                    for c in cells:
                        out[f"2d/{p.cells}.ncer_".lower(), f"2d/{p.tiles}.ncgr_".lower()].append(
                            (s.name, "A" if p.head == 1 else "B", c, x >> 12, (y >> 12) - top(p), lo, hi))
    return out


def on_screen(box, x, y, wide, high):
    """The box moved by x, y: the copy of the repeating layer that shows most of it; None if all of it is off the screen."""
    best = None
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            a, b = box[0] + x + i * wide, box[1] + y + j * high
            c, d = min(a + box[2], WIDE), min(b + box[3], HIGH)
            a, b = max(a, 0), max(b, 0)
            if c > a and d > b and (best is None or (c - a) * (d - b) > (best[2] - best[0]) * (best[3] - best[1])):
                best = a, b, c, d
    return best


def in_cell(pic, ops, cells, spots, c, box):
    """The part of a text's box that cell c shows, from the cell's own corner: (x, y, w, h) or None."""
    parts = [op.where[1:7] for op in ops if op.op == "cell" and op.where[0] == c]
    if not parts and c < len(cells):
        parts = [(*o.box, *spots[c, k]) for k, o in enumerate(cells[c]) if (c, k) in spots]
    x, y, w, h = box
    seen = []
    for ox, oy, pw, ph, px, py in parts:
        a, b, e, f = max(x, px), max(y, py), min(x + w, px + pw), min(y + h, py + ph)
        if e > a and f > b:
            seen.append((ox + a - px, oy + b - py, ox + e - px, oy + f - py))
    if not seen:
        return None
    a, b, e, f = (fn(s[i] for s in seen) for i, fn in enumerate((min, min, max, max)))
    return a, b, e - a, f - b


def texts():
    """{shot: [Text]} in the order they come up. A text that blinks counts from its first frame to its last."""
    where, ops = appearances(), letter.operations()
    found = {}
    for pic in {p.id: p for p in gfx.pictures()}.values():
        at = where.get((pic.map.lower(), pic.tiles.lower()))
        mine = [op for op in ops.get(pic.id, ()) if op.op == "text" and not op.style.startswith("sfx")]
        if not at or not mine:
            continue
        cells, spots = [], {}
        if pic.kind == "cells":
            cells = gfx.read_cells(gfx.read(pic.map))
            spots = insert._spots(cells)[0]
            wide = high = 4096  # sprites don't repeat
        else:
            high, wide = np.shape(gfx.decode(pic)[0])[:2]
        for shot, screen, c, x, y, lo, hi in at:
            for op in mine:
                box = op.where[:4] if c is None else in_cell(pic, ops[pic.id], cells, spots, c, op.where[:4])
                box = box and on_screen(box, x, y, wide, high)
                if box:
                    key = shot, screen, op.text.replace("\\n", " "), box[0] // 8, box[1] // 8
                    old = found.get(key)
                    found[key] = Text(key[2], min(lo, old.start), max(hi, old.end), screen, box, pic.id) if old else \
                        Text(key[2], lo, hi, screen, box, pic.id)
    out = collections.defaultdict(list)
    for (shot, *_), t in sorted(found.items(), key=lambda k: (k[0][0], k[1].start)):
        out[shot].append(t)
    return out


def together(a, b):
    return a.screen == b.screen and min(a.end, b.end) - max(a.start, b.start) >= LATE


def first(a, b):
    """Does the eye reach a before b? Left to right in a row, else from top to bottom."""
    row = min(a.box[3], b.box[3]) - max(a.box[1], b.box[1]) > min(a.box[3] - a.box[1], b.box[3] - b.box[1]) * 0.3
    return a.box[0] < b.box[0] if row else a.box[1] < b.box[1]


def opens(words):
    return re.search(r"(\.\.\.|--|,|[a-z])$", words) is not None


def goes_on(words):
    return re.match(r"\.\.\.|[a-z]", words) is not None


def halves(a, b):
    """Are these the first and the second half of one sentence? One of them must have dots or a comma at the cut: words set
    one by one (the poems, decision D16) have none."""
    return opens(a.words) and goes_on(b.words) and not (goes_on(a.words) and opens(b.words)) \
        and (a.words.endswith(("...", "--", ",")) or b.words.startswith("..."))


def check(shots):
    """[(shot, what is wrong, text, text)], each pair of texts once"""
    bad = {}
    for shot, ts in shots.items():
        if re.search(POEMS, shot):
            continue
        ts = [t for t in ts if not re.search(NO_HALF, t.words)]
        starts, ends = [t for t in ts if opens(t.words)], [t for t in ts if goes_on(t.words)]
        for a in starts:
            for b in ends:
                if a is b or not halves(a, b) or not together(a, b):
                    continue
                if first(b, a) and a.box[2] > b.box[0] and b.start - a.start < LATE:  # not if a stands wholly to the left
                    bad.setdefault((shot, a.words, b.words), (shot, "reads backwards", a, b))
                elif first(a, b) and a.start > b.start + 3:
                    bad.setdefault((shot, a.words, b.words), (shot, "the second half comes up first", a, b))
        for a in starts:  # noises and signs may stand in several places
            for b in starts:
                if a.words == b.words and a.id != b.id and "..." in a.words and a.start < b.start and a.screen == b.screen \
                        and abs(a.box[0] - b.box[0]) > JUMP:
                    bad.setdefault((shot, a.words, b.words), (shot, "jumps to another place", a, b))
    return [row for key, row in bad.items() if key not in OK]


def main():
    shots = texts()
    if sys.argv[1:2] == ["list"]:
        for shot, ts in shots.items():
            if sys.argv[2:] and not any(p in shot for p in sys.argv[2:]):
                continue
            for screen in "BA":
                here = [t for t in ts if t.screen == screen and any(together(t, u) for u in ts if u is not t)]
                here.sort(key=lambda t: sum(first(u, t) for u in here if u is not t))
                if here:
                    print(f"{shot} {'top' if screen == 'B' else 'bottom'}: " + " | ".join(f"[{t.start}] {t.words}" for t in here))
        return 0
    bad = check(shots)
    for shot, why, a, b in bad:
        print(f"{shot}: {why}: [{a.start}] {a.words!r} at {a.box[:2]} / [{b.start}] {b.words!r} at {b.box[:2]}  ({a.id}, {b.id})")
    print(f"{len(shots)} shots with text, {len(bad)} out of order")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
