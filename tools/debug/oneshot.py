"""Play movie shots in a throwaway build that letters only the pictures asked for: faster than a full build, and the way to see
when each bubble appears. Frames: OUT/run/v_<scene>-<shot>_NNNNN.png.

  python -X utf8 tools/debug/oneshot.py OUT PARTS SHOT..   PARTS: pieces of picture ids to letter, with commas; `-` = the original
      [--every 20] a frame every so many frames   [--hold N] stop each shot after N frames
  python -X utf8 tools/debug/oneshot.py work/preview/x s01/KNA_05_GD s01/KNA_05_GD --every 15 --hold 120"""
import argparse
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import build  # noqa: E402
import insert  # noqa: E402
import letter  # noqa: E402
import movies  # noqa: E402
import omv  # noqa: E402
import story  # noqa: E402
import view  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=Path)
    ap.add_argument("parts")
    ap.add_argument("shots", nargs="+")
    ap.add_argument("--every", type=int, default=20)
    ap.add_argument("--hold", type=int, default=0)
    a = ap.parse_args()
    lengths = movies.shots()
    if lost := [s for s in a.shots if s not in lengths]:
        sys.exit(f"no such shot (names: tools/movies.py --list): {' '.join(lost)}")
    parts = [] if a.parts == "-" else a.parts.split(",")
    rows = [r for r in story.rows() if any(p in r["id"] for p in parts)]
    files = {}
    if rows:
        letter.ONLY = {r["scene"] for r in rows}
        done, bad = letter.edits({r["id"] for r in rows})
        files, unfit = insert.insert(done)
        if bad or unfit:
            sys.exit("\n".join(map(str, [*bad, *unfit])))
        files = files | omv.moved()
    a.out.mkdir(parents=True, exist_ok=True)
    rom = a.out / "x.nds"
    rom.write_bytes(build.build(build.ROM.read_bytes(), {"data/" + n: d for n, d in files.items()}))
    view.view(rom, a.shots, lengths, a.out / "run", {n: a.hold for n in a.shots}, a.every)
    rom.unlink()
    print(len(list((a.out / "run").glob("v_*.png"))), "frames in", a.out / "run")


if __name__ == "__main__":
    main()
