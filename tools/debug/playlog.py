"""playlog.py: names the pictures of a human QA report (the skill's humanqa.py --text-convert tools/debug/playlog.py:convert).

playlog.lua logs the files the game loads. convert(in_dir, out_dir) reads each log.txt and writes a log.txt with a
`TEXT <number>` line per lettered picture among them, numbered as in build/strings.tsv (tools/tour.py). humanqa.py gives it
one logged line at a time, so a picture is known by one file: its map, or its tiles when it has no map.
"""
import collections
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO / "tools"))
import marker  # noqa: E402


def by_file():
    """{file as the game names it, lower case: numbers of its pictures}; textures and models by their bare name."""
    found = collections.defaultdict(list)
    for n, p in marker.numbered()[0].items():
        if p.kind in ("tex", "model"):
            found[Path(p.file).stem.lower()].append(n)
        else:
            found[(p.tiles if p.map == "-" else p.map).lower().removesuffix("_")].append(n)
    return found


def numbers(lines, found):
    out = []
    for line in lines:
        kind, _, name = line.strip().partition(" ")
        if kind not in ("FILE", "TEX"):
            continue
        name = name.removeprefix("data/").lower().removesuffix("_")
        for key in dict.fromkeys((name, Path(name).stem)):
            out += found.get(key, [])
    return list(dict.fromkeys(out))


def convert(in_dir, out_dir):
    found = by_file()
    for log in Path(in_dir).rglob("log.txt"):
        target = Path(out_dir) / log.parent.name
        target.mkdir(parents=True, exist_ok=True)
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
        (target / "log.txt").write_text("".join(f"TEXT {n:x}\n" for n in numbers(lines, found)), encoding="utf-8", newline="\n")
