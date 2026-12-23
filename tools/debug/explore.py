"""Run several warps at once and put their last pictures on one sheet: for looking around, not a check.

    python -X utf8 tools/debug/explore.py OUT "name:SCENE='map_3'" "x4007:GO=0x4007,ALL=1,STAGE=5" [--frames 700] [--shots 400,500]

Each argument is a name and the warp.lua variables to set, separated by commas. Pictures and logs: work/qa/OUT/<name>/,
sheet: work/qa/OUT/sheet.png. Prints each run's screens, lists and shots from the warp on.
"""
import argparse
import concurrent.futures
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
from skill import SKILL  # noqa: E402

ROOT = HERE.parent.parent
SCRIPTS = pathlib.Path(SKILL) / "scripts"


def run(job, out, frames, rom, shots):
    name, _, values = job.partition(":")
    folder = out / name
    cmd = [sys.executable, "-X", "utf8", str(SCRIPTS / "emu.py"), str(rom), "--out", str(folder), "--script", str(HERE / "warp.lua"),
           "--frames", str(frames), "--timeout", "100"]
    if shots:
        cmd += ["--shots", shots]
    for v in filter(None, values.split(",")):
        cmd += ["--var", v]
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    log = folder / "log.txt"
    lines = [x for x in (log.read_text("utf-8", "replace") if log.exists() else "").splitlines()
             if x.startswith(("screen", "LIST", "SHOT", "WARP", "SCENE", "VIEW"))]
    at = next((i for i, x in enumerate(lines) if x.startswith("WARP")), 0)
    return f"{name} exit {p.returncode}: " + " | ".join(lines[max(0, at - 4):at + 8])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("jobs", nargs="+")
    ap.add_argument("--frames", type=int, default=700)
    ap.add_argument("--shots", default="", help="extra pictures at these frames")
    ap.add_argument("--rom", type=pathlib.Path, default=ROOT / "build/osu-tatakae-ouendan-2_en.nds")
    a = ap.parse_args()
    out = ROOT / "work/qa" / a.out
    with concurrent.futures.ThreadPoolExecutor(10) as pool:
        for line in pool.map(lambda j: run(j, out, a.frames, a.rom.resolve(), a.shots), a.jobs):
            print(line[:420])
    pictures = [str(p) for p in (out / j.partition(":")[0] / "final.png" for j in a.jobs) if p.exists()]
    return subprocess.run([sys.executable, str(SCRIPTS / "sheet.py"), *pictures, "--cols", "7", "--div", "1", "--max", "21",
                           "--out", str(out / "sheet.png")]).returncode


if __name__ == "__main__":
    sys.exit(main())
