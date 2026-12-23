"""Which pictures did the graphics survey miss? A text detector over every picture script/graphics.tsv does not list.

  python -X utf8 tools/survey_ocr.py [--jobs 6]       flagged pictures -> work/gfx/ocr/flagged.txt, sheets in work/gfx/flagged/
  python -X utf8 tools/survey_ocr.py --control 270    share of listed pictures it flags, by kind, and of unlisted ones

Packs the pictures onto 810 px sheets (work/gfx/ocr/), runs only rapidocr's detector on each at 2x
(`pip install rapidocr_onnxruntime`) and flags the pictures with a text box; someone then looks at those. Recognition is left
out on purpose: its Chinese model rejects most of this lettering (it found 0 of 32 sound effects) and is five times slower.
Measured 2026-12-23: bubbles 98%, labels 97%, sound effects 57%, signs 32%, false alarms 18%.
"""
import argparse
import random
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GFX = REPO / "work/gfx"
OUT = GFX / "ocr"
engine = None


def table(path):
    return [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines()[1:]]


def start():
    global engine
    from rapidocr_onnxruntime import RapidOCR
    engine = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)


def centres(sheet):
    """(sheet, centres of the text boxes on it)."""
    import numpy as np
    from PIL import Image
    im = Image.open(OUT / f"s{sheet:03d}.png")
    boxes, _ = engine.text_detector(np.array(im.resize((im.width * 2, im.height * 2), Image.BICUBIC)))
    return sheet, [] if boxes is None else [tuple(b.mean(axis=0) / 2) for b in np.array(boxes)]


def pack(renders, out, size):
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("s*.png"):
        old.unlink()
    (out / "only.txt").write_text("\n".join(renders), encoding="utf-8")
    subprocess.run([sys.executable, "-X", "utf8", str(REPO / "tools/survey_sheets.py"), "--out", str(out), "--size", str(size),
                    "--only", str(out / "only.txt")], check=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--control", type=int)
    a = ap.parse_args()
    kind = {"survey/" * (not r[0].startswith("nested")) + r[0] + ".png": r[1] for r in table(REPO / "script/graphics.tsv")}
    every = [r[3] for r in table(GFX / "sheets/sheets.tsv")]
    todo = [n for n in every if n not in kind]
    if a.control:
        rnd = random.Random(1)
        todo = rnd.sample([n for n in every if n in kind], a.control // 2) + rnd.sample(todo, a.control // 2)
    pack(todo, OUT, 810)
    places = {}
    for r in table(OUT / "sheets.tsv"):
        places.setdefault(int(r[0]), []).append((r[3], *map(int, r[5].split(" "))))
    flagged = set()
    with ProcessPoolExecutor(a.jobs, initializer=start) as pool:
        for sheet, found in pool.map(centres, sorted(places)):
            flagged |= {n for cx, cy in found for n, x, y, w, h in places[sheet] if x <= cx < x + w and y <= cy < y + h}
    if a.control:
        for k in sorted({kind.get(n, "unlisted") for n in todo}):
            of = [n for n in todo if kind.get(n, "unlisted") == k]
            print(f"{k}: flagged {sum(n in flagged for n in of)} of {len(of)}")
        return
    (OUT / "flagged.txt").write_text("\n".join(sorted(flagged)) + "\n", encoding="utf-8")
    pack(sorted(flagged), GFX / "flagged", 1620)
    print(f"{len(todo)} unlisted pictures, {len(flagged)} flagged")


if __name__ == "__main__":
    main()
