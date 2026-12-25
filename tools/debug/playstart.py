"""playstart.py: start points for the agent playtesters, one per stage, on a frozen copy of the build.

  python -X utf8 tools/debug/playstart.py [STAGE..]   default: every stage with a card

Copies build/*.nds to work/playtest/rc.nds (once: delete it for a new release candidate), warps to each stage's opening
story (tools/debug/warp.lua), and opens a play.py session work/playtest/s_<stage>/ there with the GOD and HIT cheats.
"""
import concurrent.futures
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO / "tools"))
from skill import SKILL  # noqa: E402

SCRIPTS = Path(SKILL) / "scripts"
PLAY = REPO / "work/playtest"
ROM = PLAY / "rc.nds"
STAGES = "OS01 OS02 OS04 OS06 OS08 OS10 OSB02 OS11 OS03 OS07 OS14 OS12 OS13 OS05 OS15A OSB03 OSB01 OS09".split()
CHEATS = ["--var", "GOD=1", "--var", "HIT=0"]


def run(script, *args, log):
    with open(log, "w", encoding="utf-8") as out:
        return subprocess.run([sys.executable, "-X", "utf8", str(SCRIPTS / script), *map(str, args)], cwd=REPO,
                              stdout=out, stderr=subprocess.STDOUT).returncode


def start(stage):
    start_dir = PLAY / "start"
    state, session = start_dir / f"{stage}.dst", PLAY / f"s_{stage}"
    warp = ["--script", "tools/debug/warp.lua"]
    if run("emu.py", ROM, "--out", start_dir / stage, *warp, "--var", f"SCENE='intro_{stage}'", *CHEATS,
           "--frames", 420, "--state-out", state, log=start_dir / f"{stage}.log"):
        return stage, "warp failed"
    shutil.rmtree(session, ignore_errors=True)
    if run("play.py", session, "--rom", ROM, "--state", state, *warp, *CHEATS, "--wait", 60,
           log=start_dir / f"play_{stage}.log"):
        return stage, "session failed"
    return stage, "ready"


def main():
    (PLAY / "start").mkdir(parents=True, exist_ok=True)
    if not ROM.exists():
        shutil.copy(next((REPO / "build").glob("*_en.nds")), ROM)
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for stage, result in pool.map(start, sys.argv[1:] or STAGES):
            bad += result != "ready"
            print(stage, result, flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
