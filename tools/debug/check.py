"""Phase 2's check: the debug tool reaches everything on the current build, from cold boots only.

    python -X utf8 tools/debug/check.py [--rom FILE]

Builds, compares scenes.tsv with the scenes warp.lua has, then at the same time: warps to every scene (state and proof
shot in work/states/) and boots the edited saves of save.py up to the records' difficulty choice; shows all movie shots
with view.py (pictures in work/qa/view_all/). About four minutes with 10 emulators. Exit 0 only when all of it passed.
"""
import argparse
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import save  # noqa: E402
from skill import SKILL  # noqa: E402

ROOT = HERE.parent.parent
PY = [sys.executable, "-X", "utf8"]
SCRIPTS = pathlib.Path(SKILL) / "scripts"
# touch the title, options, records, OK; then stage 1 on easy is cleared (a refused save leaves 00 or 01 there)
SAV_ROUTE = "900 -;6 t128,96;160 -;6 t35,183;160 -;6 t58,45;60 -;6 t238,176;400 -"
SAV_FLAG = "20D73B5=03"


def listed():
    rows = [r.split("\t") for r in (HERE / "scenes.tsv").read_text("utf-8").splitlines() if r and r[0] != "#"]
    return {r[0]: r[1] for r in rows}


def in_script(rom):
    """The scenes warp.lua itself knows, with their proof bytes."""
    out = ROOT / "work/qa/scene_list"
    subprocess.run([*PY, str(SCRIPTS / "emu.py"), rom, "--out", str(out), "--script", str(HERE / "warp.lua"),
                    "--var", "LIST=1", "--frames", "20"], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    return dict(re.findall(r"^HAS (\S+)\t(\S+)", (out / "log.txt").read_text("utf-8"), re.M))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", default=str(ROOT / "build/osu-tatakae-ouendan-2_en.nds"))
    a = ap.parse_args()
    subprocess.run([*PY, str(ROOT / "tools/build.py")], cwd=ROOT, check=True)
    if not (ROOT / "work/unpacked/data/mov").is_dir():
        subprocess.run([*PY, str(ROOT / "tools/nitro.py"), "unpack"], cwd=ROOT, check=True)
    differ = set(listed().items()) ^ set(in_script(a.rom).items())
    if differ:
        print("FAIL: scenes.tsv and warp.lua differ:", *sorted(f"{n} {v}" for n, v in differ))
        return 1
    save.write_cases(ROOT / "work/saves")
    # ten emulators in all: more at once is no faster
    jobs = [
        [*PY, str(SCRIPTS / "scene_states.py"), "regen", str(HERE / "scenes.tsv"), "--rom", a.rom,
         "--warp", str(HERE / "warp.lua"), "--out", str(ROOT / "work/states"), "--jobs", "7",
         "--sav-cases", str(ROOT / "work/saves/stress_*.dsv"), "--sav-route", SAV_ROUTE, "--sav-flag", SAV_FLAG],
        [*PY, str(HERE / "view.py"), "--all", "--hold", "10", "--every", "10", "--rom", a.rom,
         "--out", str(ROOT / "work/qa/view_all"), "--jobs", "3"],
    ]
    codes = [p.wait() for p in [subprocess.Popen(j, cwd=ROOT) for j in jobs]]
    print("PASS" if not any(codes) else f"FAIL: exit codes {codes} (scenes and saves, shots)")
    return 1 if any(codes) else 0


if __name__ == "__main__":
    sys.exit(main())
