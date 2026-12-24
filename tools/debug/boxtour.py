"""Where is every picture of the script seen in the game? Tours the marker build (tools/marker.py) and measures each box.

  python -X utf8 tools/debug/boxtour.py shots [--again]    play the movie shots that show the pictures (--again: only for the
                                                           pictures not read yet, other shots, whole length)
  python -X utf8 tools/debug/boxtour.py scenes             warp to all scenes, a picture every 20 frames (menus, sprites)
  python -X utf8 tools/debug/boxtour.py more               whole songs played by themselves up to the results, the rivals, the
                                                           captain, replay, review, attract demo, lessons, longer waits
  python -X utf8 tools/debug/boxtour.py swaps              backdrops and dialogs that need a second console, shown in the
                                                           options screen
  python -X utf8 tools/debug/boxtour.py table              read all screenshots, write docs/boxes.tsv, list what was never
                                                           read
  python -X utf8 tools/debug/boxtour.py check              the width gate (phase 5): fails on a picture without box or shot

Pictures marked `no` under `used` in script/graphics.tsv are never loaded or never shown and have no box.
Screenshots: work/qa/boxtour/; the best one of each picture: work/qa/boxes/<number>.png.
docs/boxes.tsv is what the skill's boxes.py checks: one line per picture (group = its id, @2 = second copy). Its note says
where the box sits: `shows x,y WxH` = the part of the picture on screen, `at x,y` = where that part is on the 256x384 double
screen, `N frames` = the longest time a movie script keeps it up (60 a second), `room N` = tiles its file may hold.
Boxes that turn, shrink or are smaller than 16x8 can't be read by script: script/boxes_seen.tsv lists the ones looked at
by eye (id, shot, what it shows); add to it, never invent a line.
"""
import argparse
import collections
import concurrent.futures
import os
import json
import pathlib
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import gfx  # noqa: E402
import insert  # noqa: E402
import marker  # noqa: E402
import movies  # noqa: E402
import omv  # noqa: E402
import view  # noqa: E402
from skill import SKILL  # noqa: E402

ROOT = HERE.parent.parent
OUT = ROOT / "work/qa/boxtour"
BEST = ROOT / "work/qa/boxes"
TABLE, SEEN = ROOT / "docs/boxes.tsv", ROOT / "script/boxes_seen.tsv"
ROM = ROOT / "build/marker.nds"
JOBS = 5  # `shots` and `scenes` can run side by side: ten emulators in all, more are no faster


def occurrences():
    """{picture number: [(shot, first frame, last frame)]} from the movie scripts."""
    _, first = marker.numbered()
    low = {(m.lower(), t.lower()): n for (m, t), n in first.items()}
    out = collections.defaultdict(list)
    for s in omv.shots().values():
        for y in s.layers:
            tracks = [y.maps, y.tiles, y.numbers[0]]
            times = sorted({k[0] for tr in tracks for k in tr if k[0] < s.length} | {0})
            run = None
            for a, b in zip(times, times[1:] + [s.length]):
                m, t, on = (omv.at(k, a)[1] if k else "" for k in tracks)
                n = low.get((f"2d/{m}.nscr_".lower(), f"2d/{t}.ncgr_".lower())) if m and t and on & 1 else None
                if run and run[0] == n:
                    run[2] = b
                else:
                    run = [n, a, b]
                    if n:
                        out[n].append((s.name, run))
        for p in s.sprites:
            n = low.get((f"2d/{p.cells}.ncer_".lower(), f"2d/{p.tiles}.ncgr_".lower()))
            on = p.tracks[1] or [(0, 1)]
            for (a, v), (b, _) in zip(on, on[1:] + [(s.length, 0)]):
                if n and v & 1 and min(b, s.length) > a:
                    out[n].append((s.name, [n, a, min(b, s.length)]))
    return {n: [(name, a, b) for name, (_, a, b) in o] for n, o in out.items()}


def play(holds, tag, every):
    lengths = movies.shots()
    names = sorted(holds)
    blocks, size = [[]], 0
    for n in names:  # blocks of about equal playing time
        if size > 2200:
            blocks.append([])
            size = 0
        blocks[-1].append(n)
        size += holds[n] + 30
    bad = {}

    def boot(i, names):
        out = OUT / f"{tag}{i:03d}"
        stamp = f"{ROM.stat().st_mtime} {[(n, holds[n]) for n in names]}"  # an interrupted tour goes on where it stopped
        if (out / "done").exists() and (out / "done").read_text() == stamp:
            return {}
        r = view.view(ROM, names, lengths, out, holds, every)
        if not r:
            (out / "done").write_text(stamp)
        return r
    with concurrent.futures.ThreadPoolExecutor(JOBS) as pool:
        jobs = [pool.submit(boot, i, b) for i, b in enumerate(blocks)]
        for j in concurrent.futures.as_completed(jobs):
            bad.update(j.result())
    print(f"{len(names)} shots, {sum(holds.values())} frames in {len(blocks)} boots; not shown: {bad or 'none'}")
    return 1 if bad else 0


def shots(again):
    occ = occurrences()
    if again:
        got = found()
        occ = {n: o for n, o in occ.items() if n not in got}
        holds = {}
        for n, o in occ.items():
            for name, a, b in sorted(o, key=lambda r: a_long(r))[:3]:
                holds[name] = max(holds.get(name, 0), b)
        return play(holds, "again", 5)
    holds = collections.defaultdict(int)
    for n, o in sorted(occ.items(), key=lambda i: len(i[1])):  # the pictures with the least choice first
        def cost(r):
            name, a, b = r
            return max(holds[name], look(a, b)) - holds[name] + (30 if not holds[name] else 0) + (200 if b - a < 30 else 0)
        name, a, b = min(o, key=cost)
        holds[name] = max(holds[name], look(a, b))
    return play(holds, "shot", 15)


def look(a, b):
    """The frame to look at a picture that is up from a to b: in the middle, but not long after it came."""
    return min((a + b) // 2, a + 50) + 1


def a_long(r):
    return r[1] - r[2]


def scenes():
    return subprocess.run([sys.executable, "-X", "utf8", str(pathlib.Path(SKILL) / "scripts/scene_states.py"), "regen",
                           str(HERE / "scenes.tsv"), "--rom", str(ROM), "--warp", str(HERE / "warp.lua"), "--var", "SNAP=20",
                           "--out", str(OUT / "scenes"), "--jobs", str(JOBS)], cwd=ROOT).returncode


# Pictures of wireless play, save errors and rare settings: no warp gets there. Each is loaded in place of another file of a
# screen that shows one of the same kind, so size and place on the layer are the game's, the screen around it isn't.
# {folder: (scene, {file: file loaded instead}, warp.lua options)}, files under data/ without the `_` at the end.
OPTIONS = "2d/menu/option_bg_t1"
SWAPS = {pathlib.Path(new).name: ("options", {f"{OPTIONS}.{e}": f"{new}.{e}" for e in ("NSCR", "NCGR", "NCLR")}, more) for new, more in [
    *((f"2d/{n}", {}) for n in ("bg/budeverr menu/demo_bg_demo menu/m_ghost_bg_t menu/m_ghost_bg_t2 menu/setup_bg_t2 menu/setup_bg_t3 "
                                "menu/setup_bg_t4 menu/setup_bg_t5 menu/option_bg_t0 menu/moption_bg_b").split()),
    *((f"2d/menu/stgsel_bg_t2_{d}{cleared}", {}) for d in range(4) for cleared in range(2)),
    *((f"2d/menu/{n}_bg2_t{d}", {}) for n in ("glry",) for d in range(4)), *((f"2d/menu/hiscr_bg_t{d}", {}) for d in range(4)),
    *((f"2d/menu/mvs_chr{n:02d}", {"SCROLL": 256}) for n in range(1, 17))]}
SWAPS |= {n: ("link_result_vs", {f"2d/hk/M02_0d.{e}": f"2d/hk/{n}.{e}" for e in ("NSCR", "NCGR", "NCLR")}, {})
          for n in ("M02_1d", "M02_1l", "M02_1w")}
SWAPS |= {n: ("link_lost", {"menu/merror_coop_dlg.gui": f"menu/{n}.gui"}, {}) for n in (  # dialogs
    "merror_dlg merror_option_dlg quit_dlg save_dlg ghost_baddata_dlg ghost_get_dlg mmcsel_dlg mmcsel_coop_dlg "
    "mmcstart_song_dlg mmcstart_song_coop_dlg msong_scroll demo_send sendreplay").split()}
SWAPS |= {f"{n}_{k}": ("link_lost", {"menu/merror_coop_dlg.gui": f"menu/{n}.gui"}, {"DIALOG": k}) for n, k in (  # their other states
    ("mmcsel_coop_dlg", 0), ("mmcstart_song_coop_dlg", 2))}


# Pictures that only a difficulty, a rank or a played song brings up: folder: (scene, frames, warp.lua options)
MORE = {f"rank_{n:02d}": ("rank", 460, {"SCORE": score}) for n, score in enumerate(
    (400000, 1500000, 3000000, 6000000, 10000000, 15000000, 20000000, 25000000, 35000000, 50000000, 70000000), 2)}
MORE |= {f"{scene}_{d}": (scene, 560, {"DIFF": d}) for d in (0, 2, 3) for scene in (
    "map_all", "map_3", "map_6", "records_all", "records_stage", "records_detail", "gallery_stages", "gallery_level", "link_songs_vs",
    "link_songs_coop")}
MORE |= {"spin": ("play_OS13", 4300, {"SNAP": 10, "GOD": 1, "HIT": 0, "SPIN": 1}),  # its spinner comes at frame 3740
         "cheer_rivals": ("play_OS02", 1500, {"SNAP": 5, "GOD": 1, "HIT": 0, "DIFF": 3, "COMBO": 29}),
         "cheer_finale": ("play_OS15A", 5000, {"SNAP": 10, "GOD": 1, "HIT": 0, "DIFF": 3, "COMBO": 29}),
         "cheer_both": ("play_OS15B", 12500, {"SNAP": 10, "GOD": 1, "HIT": 0, "DIFF": 3, "COMBO": 29}),
         "captain": ("play_OS01", 900, {"SNAP": 5, "FAIL": 1, "DIFF": 0}),
         "captain_rivals": ("play_OS02", 900, {"SNAP": 5, "FAIL": 1, "DIFF": 0}),
         "review": ("over_review", 1500, {"SNAP": 10, "REVIEW": 4000}),
         "replay_pause": ("review_pause", 1700, {"SNAP": 10}),
         "send_replay": ("demo_send", 560, {"SEND": 2}),
         "attract": ("title", 3300, {"SNAP": 30}),
         "versus": ("link_play_vs", 2600, {"SNAP": 10, "GOD": 1, "HIT": 0}),
         "lessons": ("tutorial", 9000, {"SNAP": 30, "GOD": 1, "HIT": 0, "SPIN": 1}),
         "credits": ("ending", 18000, {"SNAP": 120})}  # the shot viewer's clock stops after 3,200 frames
# whole songs: the results show a thumbnail of each part only after a real game
MORE |= {f"song_{s}": (f"play_{s}", 13500, {"SNAP": 60, "GOD": 1, "HIT": 0, "SPIN": 1}) for s in (
    "OS01", "OS02", "OS04", "OS13", "OSB01", "OSB03")}


def boot(rom, out, scene, frames, options):
    """Runs one scene; returns its log, or None if the run failed or the scene wasn't reached."""
    args = [f"--var={k}={v!r}" for k, v in {"SCENE": scene, "SNAP": 20, **options}.items()]
    if {"DIALOG", "SEND"} & set(options):  # hooks on code that runs once: the fast emulation misses them
        args.append("--debugger")
    r = subprocess.run([sys.executable, "-X", "utf8", str(pathlib.Path(SKILL) / "scripts/emu.py"), str(rom), "--out", str(out), "--script",
                        str(HERE / "warp.lua"), *args, "--frames", str(frames), "--timeout", str(110 + frames // 25)],cwd=ROOT, capture_output=True, text=True)
    log = out / "log.txt"
    text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
    return text if r.returncode == 0 and f"WARP {scene} " in text else None


def swap_pairs(files):
    """warp.lua's SWAP for {file: file loaded instead}."""
    return " ".join(f"{a}={b}" for a, b in files.items() if ".N" not in b or (gfx.SRC / f"{b}_").exists())  # some share a palette


def swaps():
    def swap(name):
        scene, files, options = SWAPS[name]
        pairs = swap_pairs(files)
        log = boot(ROM, OUT / "swap" / name, scene, 560, {"SNAP": 40, "SWAP": pairs, **options})
        return (log or "").count("SWAP ") >= pairs.count("=")
    return pooled(swap, list(SWAPS))


def more():
    return pooled(lambda name: boot(ROM, OUT / "more" / name, *MORE[name]), list(MORE))


def pooled(run, names):
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        bad = [name for name, good in zip(names, pool.map(run, names)) if not good]
    print(f"{len(names)} runs; failed: {bad or 'none'}")
    return 1 if bad else 0


def read(path):
    """{picture number: (blocks seen, x, y, w, h on screen, dx, dy or None)}; screen = picture + (dx, dy)."""
    try:
        rgb = np.array(Image.open(path).convert("RGB"))
    except OSError:
        return {}
    out = {}
    assert rgb.shape[0] == 384, path  # the two screens
    for half in range(0, rgb.shape[0], 192):
        blocks = marker.read_blocks(rgb[half:half + 192])
        numbers = collections.Counter(v for _, _, tag, v in blocks if tag == 0)
        for n, c in numbers.items():
            mine = [(x, y) for x, y, tag, v in blocks if tag == 0 and v == n]
            x0, y0 = min(p[0] for p in mine), min(p[1] for p in mine)
            x1, y1 = max(p[0] for p in mine) + 16, max(p[1] for p in mine) + 8
            # block numbers beside this picture's own blocks tell where the picture lies
            near = [(x, y, v) for x, y, tag, v in blocks if tag == 1 and
                    any((abs(x - a), abs(y - b)) in ((16, 0), (0, 8)) for a, b in mine)]
            if n not in out or c > out[n][0]:
                out[n] = c, x0, y0 + half, x1 - x0, y1 - y0, near
    return out


def _read_all(paths):
    return [(str(p), read(p)) for p in paths]


def readings():
    """{path: read(path)} of every screenshot; what was read before comes from work/qa/boxtour/read.pickle."""
    stamps = {str(p): p.stat().st_mtime for p in sorted(OUT.rglob("*.png")) if p.name[:2] in ("v_", "s_")}
    store = OUT / "read.json"
    old = json.loads(store.read_text(encoding="utf-8")) if store.exists() else {}
    out = {p: old[p] for p, t in stamps.items() if p in old and old[p][0] == t}
    todo = [p for p in stamps if p not in out]
    with concurrent.futures.ProcessPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
        for part in pool.map(_read_all, [todo[i:i + 60] for i in range(0, len(todo), 60)]):
            out.update((p, (stamps[p], r)) for p, r in part)
    store.write_text(json.dumps(out), encoding="utf-8")
    return {p: {int(n): r for n, r in out[p][1].items()} for p in stamps}  # JSON turns the numbers into text


def found():
    """{picture number: [(blocks, shot path, x, y, w, h, near)], best first}"""
    # a tilted or covered block can read as another valid number: believe it only in a shot whose script shows it
    by_script = {n: {name.replace("/", "-") for name, _, _ in o} for n, o in occurrences().items()}
    out = collections.defaultdict(list)
    for p, r in readings().items():
        name = pathlib.Path(p).stem
        for n, (c, *rest) in r.items():
            if name[0] == "s" and c >= (3 if n in by_script else 1) or name[2:].rsplit("_", 1)[0] in by_script.get(n, ()):
                out[n].append((c, p, *rest))
    pics, _ = marker.numbered()
    out = {n: v for n, v in out.items() if n in pics}
    return {n: sorted(v, key=lambda r: -r[0])[:5] for n, v in out.items()}


def text_lines():
    """The script as boxes.py reads it: every picture is a group of its own."""
    rows = {r[0]: r for r in gfx.table(gfx.ROWS)}
    names = [(p.png.removesuffix(".png"), rows[p.id][4]) for p in marker.numbered()[0].values() if rows[p.id][3] != "no"]
    return "".join(f"{n}\t{n}\t{jp}\t\n" for n, jp in names)


def table():
    pics, _ = marker.numbered()
    got, occ = found(), occurrences()
    rows = {r[0]: r for r in gfx.table(gfx.ROWS)}
    room = {(u.map, u.tiles): u.room for u in insert.users()}
    seen = {r[0]: r for r in gfx.table(SEEN)} if SEEN.exists() else {}
    BEST.mkdir(parents=True, exist_ok=True)
    lines, missing, unused = [], [], 0
    shown = [f"{p.id} (blocks {got[n][0][0]}): {got[n][0][1]}" for n, p in pics.items() if rows[p.id][3] == "no" and n in got]
    if shown:  # never loaded or never shown, says graphics.tsv: it must not turn up either
        print("marked `no` under `used` in script/graphics.tsv, but seen:", *shown, sep="\n  ")
    for n, p in pics.items():
        if rows[p.id][3] == "no":
            unused += 1
            continue
        name = p.png.removesuffix(".png")
        jp = rows[p.id][4]
        times = [b - a for _, a, b in occ.get(n, [])]
        extra = (f", {max(times)} frames" if times else "") + (f", room {room[p.map, p.tiles]}" if p.kind in ("screen", "cells") else "")
        if n in got:
            c, path, x, y, w, h, near = got[n][0]
            shot = BEST / f"{n:04d}.png"
            shutil.copyfile(path, shot)
        if name in seen:  # also where the script takes a picture shown twice at once for one box
            lines.append(f"{name}\tpx\t{seen[name][2]}\t{seen[name][1]}\tby eye: {seen[name][3]}{extra}")
        elif n in got:
            where = ""
            if p.kind == "screen" and near:
                pw = gfx.read_screen(gfx.read(p.map)).w
                votes = collections.Counter((bx - v % (pw // 16) * 16, by - v // (pw // 16) * 8) for bx, by, v in near)
                (dx, dy), _ = votes.most_common(1)[0]
                where = f"shows {x - dx},{y % 192 - dy} {w}x{h} "
            if (OUT / "swap") in pathlib.Path(path).parents:
                extra += ", swapped into the options screen"
            lines.append(f"{name}\tpx\t{w}\t{shot.relative_to(ROOT).as_posix()}\t{where}at {x},{y} {w}x{h}{extra}")
        else:
            missing.append((n, name, rows[p.id][1], len(times), jp[:30]))
    TABLE.write_text("# group\twrap\tline_max\tshot\tnote\n" + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    (OUT / "missing.tsv").write_text("".join("\t".join(map(str, m)) + "\n" for m in missing), encoding="utf-8", newline="\n")
    print(f"{len(lines)} of {len(pics) - unused} boxes measured ({unused} unused pictures left out); "
          f"{len(missing)} missing: work/qa/boxtour/missing.tsv")
    return 1 if missing or shown else 0


def check():
    """The skill's width gate: every picture the game uses has a measured box, and its shot exists."""
    text = ROOT / "work/text.tsv"
    text.write_text(text_lines(), encoding="utf-8", newline="\n")
    return subprocess.run([sys.executable, "-X", "utf8", str(pathlib.Path(SKILL) / "scripts/boxes.py"), str(text), str(TABLE),
                           "--root", str(ROOT)]).returncode


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("shots", "scenes", "more", "swaps", "table", "check"))
    ap.add_argument("--again", action="store_true")
    a = ap.parse_args()
    return shots(a.again) if a.cmd == "shots" else {"scenes": scenes, "more": more, "swaps": swaps, "table": table, "check": check}[a.cmd]()


if __name__ == "__main__":
    sys.exit(main())
