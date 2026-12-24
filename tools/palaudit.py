"""Which lettered pictures were drawn with a palette that the game never loads together with them? Their letters get wrong
colours in the game, although the PNG looks right.

  python -X utf8 tools/palaudit.py     after `tools/tour.py run`; exit code 1 when there is one

Movies: by the palettes in their scripts. Menus and song screens: by the files that the runs of the tour opened. A picture that
no run loads is counted, not judged. Fix: MENU_PALETTES or CELL_PALETTES in gfx.py, `gfx.py list`, new colours in gfx/letters.
"""
import collections
import sys

import gfx
import letter
import omv

LOGS = gfx.REPO / "work/qa/tour_run"


def suspects(logs=LOGS):
    """(lines, number of pictures that no run loads)"""
    lettered = set(letter.operations())
    layers = gfx.movie_palettes()
    sprites = collections.defaultdict(set)
    for s in omv.shots().values():
        for p in s.sprites:
            if p.names:
                sprites[f"2d/{p.cells}.ncer_".lower(), f"2d/{p.tiles}.ncgr_".lower()].add(f"2d/{p.names[-1]}.nclr_".lower())
    loaded = collections.defaultdict(list)  # {file: the files of each run that opens it}
    for log in logs.glob("*/*/*/log.txt"):
        files = {line[10:].lower().rstrip("_") for line in log.read_text(encoding="utf-8", errors="replace").splitlines()
                 if line.startswith("FILE data/")}
        for f in files:
            loaded[f].append(files)
    if not loaded:
        sys.exit(f"no logs in {logs}: run tools/tour.py run first")
    out, unseen = [], 0
    for p in gfx.pictures():
        if p.id not in lettered or p.palette == "-" or p.kind == "model":
            continue
        key, pal = (p.map.lower(), p.tiles.lower()), p.palette.lower()
        known = sprites.get(key) or {k.lower() for k in layers.get(key, ())}
        if known:
            if pal not in known:
                out.append(f"{p.id}: {p.palette}, the game uses {' '.join(sorted(known)[:3])}")
            continue
        runs = loaded.get(p.tiles.lower().rstrip("_"), [])
        unseen += not runs
        if runs and not any(pal.rstrip("_") in r for r in runs):
            near = p.tiles.lower().rsplit("/", 1)[0]
            always = set.intersection(*({f for f in r if f.endswith(".nclr") and f.rsplit("/", 1)[0] == near} for r in runs))
            out.append(f"{p.id}: {p.palette} is never loaded with it; always there: {' '.join(sorted(always)[:8])}")
    return out, unseen


def main():
    out, unseen = suspects()
    print("\n".join(out + [f"{len(out)} pictures with a wrong palette, {unseen} that no run loads"]))
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main())
