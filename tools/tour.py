"""The QA tour (phase 8): the build and the original in the same places, as contact sheets for the reviewers.

  python -X utf8 tools/tour.py run [PART..]    warp both ROMs through RUNS below (menus, wireless, stage flow, swapped backdrops,
                                               edited saves, whole songs); a run is skipped while the script and the
                                               files of the ROM that it loads stay the same (tools/fresh.py)
  python -X utf8 tools/tour.py sheets          contact sheets work/qa/tour/<group>/<name>_<n>.png, the build on the left, the
                                               original on the right; also the coverage logs in work/qa/cover/
                                               (parts, e.g. `movies/ plain/`: only those, without the logs; not during `run`)
  python -X utf8 tools/tour.py cover           textcover.py: every picture with text was on one of the sheets' scenes, or is
                                               waived in docs/text_unshown.tsv
  python -X utf8 tools/tour.py boxes           are the words of the buttons in script/centred.tsv centred?
  python -X utf8 tools/tour.py review [--passes 2] [--jobs 6] [PART..]    manifest, verdicts by the review agent
                                               (docs/visual-qa-brief.md)
  python -X utf8 tools/tour.py issues          what they found, as work/qa/repairs/<letters file>.txt for the repair agents
                                               (docs/graphics-brief.md, "Repairs after the QA tour")
  python -X utf8 tools/tour.py check           phase 8's check: smoke, verdicts, coverage, buttons

PART: only runs or sheets with this in the name. The movie sheets come from the screenshots of tools/shotcheck.py (command at
its top; take them first): for every shot the fewest frames that show each of its texts at its best. `sheets` needs them.
Sheets: two columns of moments at double size (songs and shots without lettering: more, at the game's size). A screen that is
blank in the build and the original is left out.
"""
import argparse
import collections
import concurrent.futures
import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # else every process takes memory for a thread per core, and runs out of it
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "tools"), str(REPO / "tools/debug")]
import boxtour  # noqa: E402
import fresh  # noqa: E402
import gfx  # noqa: E402
import letter  # noqa: E402
import marker  # noqa: E402
import movies  # noqa: E402
import save  # noqa: E402
import shotcheck  # noqa: E402
import story  # noqa: E402
import view  # noqa: E402
from skill import SCRIPTS  # noqa: E402

sys.path.append(SCRIPTS)
import pool  # noqa: E402

QA = REPO / "work/qa"
RAW, OUT, COVER, SAVES = QA / "tour_run", QA / "tour", QA / "cover", REPO / "work/saves"
JP_CLOSE = QA / "view_jp_close"  # the original at the frames that story.SHOTS (every 20th) does not have
ROMS = {"en": view.ROM, "jp": next((REPO / "rom").glob("*.nds"))}
AGENT = "antigravity:gemini-4-neon-high"
WAIVED, CENTRED = REPO / "docs/text_unshown.tsv", REPO / "script/centred.tsv"
SONG = 17000  # frames that the longest song with its result screen stays under
RESULTS, OVER = 0x8006, 0x8005  # screens that end a song


def scene_rows():
    lines = (REPO / "tools/debug/scenes.tsv").read_text(encoding="utf-8").splitlines()
    for line in lines:
        if line and line[0] != "#":
            name, flag, frames = line.split("\t")
            at, value = flag.split("=")
            yield name, {"SCENE_FLAG": int(at, 16), "SCENE_VAL": int(value, 16)}, int(frames)


def runs():
    """{group/name: (scene, frames, options of warp.lua and tourlog.lua, save or None, moments to pick)}"""
    out = {}
    for name, flag, frames in scene_rows():
        group = "wireless" if name.startswith(("link", "guest")) else \
            "flow" if re.search(r"_OSB?\d|over|lose|outro|^(rankup|block|bonus|clear|ending)_?", name) else "menus"
        out[f"{group}/{name}"] = name, frames, {**flag, "SETTLE": 400, "SNAP": 20}, None, 4
    # play_OS07 loads s07/IN_03_e/bg1_s right after frame 830, so give it longer to settle for textcover.py
    s, f, opts, sav, n = out["flow/play_OS07"]
    out["flow/play_OS07"] = s, f, {**opts, "SETTLE": 700}, sav, n
    for name, (scene, frames, options) in boxtour.MORE.items():
        if name == "credits":  # both screens scroll on by 384 pixels in 960 frames
            out["songs/credits"] = scene, frames, options, None, 24
        elif name == "lessons":
            out["songs/lessons"] = scene, frames, options, None, 16
        elif not name.startswith("song_"):
            out[f"more/{name}"] = scene, frames, {"SNAP": 20, **options}, None, 6
    out["more/easy"] = "play_OS01", 1300, {"SNAP": 20, "DIFF": 0, "GOD": 1}, None, 6
    # what shows for less than a second after a press: the words on the stage card's button and in the pause
    out["more/card_ok"] = "card_ok", 1300, {"SNAP": 5}, None, 8
    out["more/pause_quit"] = "pause_quit", 1500, {"SNAP": 5}, None, 6
    for name, (scene, files, options) in boxtour.SWAPS.items():
        out[f"swapped/{name}"] = scene, 560, {"SNAP": 40, "SWAP": boxtour.swap_pairs(files), **options}, None, 1
    for case in save.CASES:
        for scene in ("records", "records_detail", "rank", "difficulty", "map_all", "gallery_all", "gallery_stages"):
            out[f"saves/{case.removeprefix('stress_')}_{scene}"] = scene, 900, {"SNAP": 40, "KEEP": 1}, case, 2
    for scene in ("link_host_coop", "link_wait_coop", "link_wait_vs", "link_team_coop", "link_team_vs", "link_result_coop", "link_result_vs",
                  "guest_wait_coop", "guest_wait_vs"):
        out[f"names/{scene}"] = scene, 1200, {"SNAP": 40, "NAMECHAR": ord("W")}, None, 2
    # Songs that play themselves to the result screen, for what is laid over them (score, combo, marks, spinners) and the way out.
    # A sample: the interface is the same in all, and the story in every song is on the movie sheets, shot by shot.
    # good = 300s on normal; bad = 50s with little life on hard, so the sad scenes come; extra = the cheerleaders
    end = {"UNTIL": RESULTS, "STAY": 600, "SNAP": 60}
    for s in ("OS01", "OS13", "OSB01"):
        out[f"songs/{s}_good"] = f"play_{s}", SONG, {**end, "HIT": 0, "SPIN": 1, "GOD": 1}, None, 12
    for s in ("OS05", "OS11"):
        out[f"songs/{s}_bad"] = f"play_{s}", SONG, {**end, "HIT": 2, "LIFE": 12, "DIFF": 2}, None, 12
    out["songs/OS04_extra"] = "play_OS04", SONG, {**end, "HIT": 1, "SPIN": 1, "DIFF": 3, "GOD": 1}, None, 12
    out["songs/OS15A_good"] = "play_OS15A", 2 * SONG, {**end, "HIT": 0, "GOD": 1}, None, 16  # both parts of the finale
    out["songs/versus"] = "link_play_vs", SONG, {**end, "HIT": 0, "GOD": 1}, None, 12
    out["songs/coop"] = "link_play_coop", SONG, {**end, "HIT": 0, "GOD": 1}, None, 12
    return out


def wanted(names, parts):
    return [n for n in names if not parts or any(p in n for p in parts)]


def run(parts):
    save.write_cases(SAVES)
    todo, sums = runs(), {k: hashlib.sha1(r.read_bytes()).hexdigest() for k, r in ROMS.items()}
    lua = b"".join((REPO / "tools/debug" / f).read_bytes() for f in ("warp.lua", "tourlog.lua"))
    warp = (REPO / "tools/debug/warp.lua").as_posix()

    def folder(n):
        return RAW / n

    def start(n):
        lang, name = n.split("/", 1)
        scene, frames, options, sav, _ = todo[name]
        shutil.rmtree(folder(n), ignore_errors=True)
        folder(n).mkdir(parents=True)
        given = [f"--var={k}={v!r}" for k, v in {"WARP": warp, "SCENE": scene, **options}.items()]
        if {"DIALOG", "SEND"} & set(options):  # hooks on code that runs once: the fast emulation misses them
            given.append("--debugger")
        # emu.py's own limit starts when it gets one of the machine's emulator slots; the outer one also covers the wait
        code = pool.run_cmd([sys.executable, "-X", "utf8", f"{SCRIPTS}/emu.py", str(ROMS[lang]), "--out", str(folder(n)), "--frames",
                             str(frames), "--script", str(REPO / "tools/debug/tourlog.lua"), *given, "--timeout", "400",
                             *(["--sav", str(SAVES / f"{sav}.dsv")] if sav else [])], str(folder(n)) + ".log", 3600)
        log = text(folder(n) / "log.txt")
        if code or f"WARP {scene} " not in log and "SCENE_OK" not in log:  # title and notice are on the way: no warp
            return code or 5
        if "SWAP" in options and log.count("SWAP ") < options["SWAP"].count("="):
            return 7
        return 6 if "SCENE_FLAG" in options and "SCENE_OK" not in log or "UNTIL" in options and "UNTIL_OK" not in log else 0

    def key(n, rom):
        return hashlib.sha1(lua + (rom + repr(todo[n.split("/", 1)[1]])).encode()).hexdigest()

    now = {lang: fresh.parts(str(r)) for lang, r in ROMS.items()}  # also remembers this build for the next one

    def current(n):
        """Made by the same script on this ROM, or on an earlier build whose files it loaded are still the same."""
        mark = text(folder(n) / "done").strip()
        if mark == key(n, sums[n[:2]]):
            return True
        for old in fresh.FOLDER.glob("*.json"):
            if mark == key(n, old.stem):
                return not fresh.stale_run(text(folder(n) / "log.txt"), fresh.known(old.stem), now[n[:2]])
        return False

    names = [f"{lang}/{n}" for n in wanted(todo, parts) for lang in ROMS]
    due = [n for n in names if not current(n)]
    got = pool.run_pool(due, start, workers=9, cost=lambda n: todo[n.split("/", 1)[1]][1], marker=lambda n: folder(n) / "done",
                        key=lambda n: key(n, sums[n[:2]]))
    bad = {n: r for n, r in got.items() if r.startswith("FAIL")}
    print(f"{len(names)} runs, {len(names) - len(due)} of them still current; failed: {bad or 'none'}")
    return 1 if bad else 0


def text(path):
    return path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""


def stills(folder):
    return {int(p.stem[2:]): p for p in folder.glob("s_*.png")}


def pick(paths, n, even):
    """n frames of {frame: path}, the last one always: spread evenly, or those that differ most from each other. n may also be
    the frames themselves."""
    if isinstance(n, tuple):
        return sorted({min(paths, key=lambda f: abs(f - want)) for want in n}) if paths else []
    small = {}
    for f, p in sorted(paths.items()):
        with Image.open(p) as im:
            a = np.asarray(im.convert("L").resize((64, 96), Image.Resampling.BOX), dtype=np.int16)
        if a.std() > 6:  # not a fade
            small[f] = a
    frames = sorted(small)
    if not frames:
        return [max(paths)] if paths else []
    if even:
        return [frames[round(i * (len(frames) - 1) / (n - 1))] for i in range(n)] if len(frames) > n else frames
    got = [frames[-1]]
    while len(got) < n:
        far = {f: min(np.abs(small[f] - small[g]).mean() for g in got) for f in frames}
        f = max(far, key=far.get)
        if far[f] < 2.5:
            break
        got.append(f)
    return sorted(got)


def nearest(paths, f):
    return paths[min(paths, key=lambda g: abs(g - f))] if paths else None


def screens(*paths):
    """Which screens of these shots are worth a look, (0,) top, (1,) bottom or both: one that is of a single colour in all of
    them, the skip button aside, is left out."""
    busy = set()
    for p in filter(None, paths):
        with Image.open(p) as im:
            a = np.array(im.convert("L"), dtype=float)
        a[352:, 224:] = a[383, 0]
        busy |= {k for k in (0, 1) if a[192 * k:192 * k + 192].std() > 3}
    return tuple(sorted(busy)) or (0, 1)


def pack(moments, cols, lines):
    """Moments with the screens to show, spread over sheets: [[(column, screens above it, moment, screens)]]"""
    out, room = [], 2 * lines  # screens in one column
    col, used = cols, 0
    for m in moments:
        show = screens(*m[1:])
        if used + len(show) > room or col == cols:
            col, used = (col + 1, 0) if col < cols - 1 else (0, 0)
            if col == 0:
                out.append([])
        out[-1].append((col, used, m, show))
        used += len(show)
    return out


def draw(target, cells, cols, zoom):
    """One sheet: the build's columns on the left, the original's on the right"""
    w, h, top = 256 * zoom + 6, 192 * zoom + 2, 14
    high = max(above * h + (above + 1) * top + len(show) * h for _, above, _, show in cells)
    sheet = Image.new("RGB", (2 * cols * w + 12, high), "#303848")
    d = ImageDraw.Draw(sheet)
    for side in (0, 1):
        for col, above, m, show in cells:
            x, y = side * (cols * w + 12) + col * w, above * (h + top)
            d.text((x + 3, y + 1), f"{('EN', 'JP')[side]} {m[0]}"[:42 * zoom], fill="#ffff00")
            if m[1 + side]:
                with Image.open(m[1 + side]) as im:
                    for i, k in enumerate(show):
                        part = im.convert("RGB").crop((0, 192 * k, 256, 192 * k + 192)).resize((256 * zoom, 192 * zoom), Image.Resampling.NEAREST)
                        sheet.paste(part, (x + 3, y + top + i * h))
            if len(show) == 2:
                d.line((x + 3, y + top + h - 1, x + 2 + 256 * zoom, y + top + h - 1), fill="#00a0ff")
    d.rectangle((cols * w + 2, 0, cols * w + 8, high), fill="#ffffff")
    target.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(target)


def movie_moments():
    """({shot: [frames that show its texts]}, {picture id: is it on one of them}) from the screenshots of shotcheck.py."""
    _, _, frames, rows = shotcheck.find()
    up = story.shown()
    good = collections.defaultdict(list)
    for i, _, shot, _, best in rows:
        if best:
            good[shot].append((i, set(best[4])))
    lettered, seen = letter.operations(), {i for i, _, _, _, best in rows if best}
    read = {r[:2] for r in rows if r[4]}
    blind = {i for i, ops in lettered.items() if any(o.op == "text" and (i, o.text) not in read for o in ops)}
    for i in sorted(blind):  # a text of it is turned, stretched, in multi cells: three moments of the picture's longest time
        for shot, a, b in sorted(up.get(i, ()), key=lambda r: r[1] - r[2])[:1]:
            have = frames.get(shot.replace("/", "-").lower(), {})
            for q in (1, 2, 3):
                near = min(have, key=lambda f: abs(f - (a + (b - a) * q // 4)), default=None)
                if near is not None and a - 10 <= near <= b + 10:
                    good[shot].append((i, {near}))
                    seen.add(i)
    out = {}
    for shot, texts in good.items():
        left, out[shot] = list(texts), []
        while left:
            every = sorted(set().union(*(s for _, s in left)))
            most = max(sum(f in s for _, s in left) for f in every)
            every = [f for f in every if sum(f in s for _, s in left) == most]
            f = every[len(every) // 2]  # not the first: it may still be fading in
            out[shot].append(f)
            left = [t for t in left if f not in t[1]]
        out[shot].sort()
    return out, seen, frames


def same_frames(moments):
    """{shot: {frame: screenshot of the original}}. Effects and titles move, so every moment is taken at the same frame, or the
    one next to it: close shots have every 3rd."""
    def have():
        out = story.screenshots(story.SHOTS)
        for shot, got in story.screenshots(JP_CLOSE).items():
            out[shot].update(got)
        return out
    old = have()
    lack = sorted(s for s, f in moments.items()
                  if set(f) - {g + d for g in old.get(s.replace("/", "-").lower(), ()) for d in (-1, 0, 1)})
    if lack:
        tag = f"{len(list(JP_CLOSE.glob('*')))}_" if JP_CLOSE.exists() else ""
        subprocess.run([sys.executable, "-X", "utf8", str(REPO / "tools/debug/view.py"), *lack, "--rom", str(ROMS["jp"]), "--hold", "0",
                        "--every", "3", "--out", str(JP_CLOSE), "--tag", tag, "--jobs", "3"], cwd=REPO, check=True)
        old = have()
    return old


def movie_sheets(emit):
    moments, seen, frames = movie_moments()
    old, rank = same_frames(moments), story.play_order()
    by_scene, plain = collections.defaultdict(list), []
    names = {s.replace("/", "-").lower(): s for s in movies.shots()}
    shown = {s.lower(): f for s, f in moments.items()}
    for key, shot in sorted(names.items(), key=lambda n: (rank.get(n[1].lower(), 9e9), n[1])):
        have = frames.get(key)
        if not have or shot.startswith(shotcheck.NOT_DRAWN):
            continue
        if fs := shown.get(shot.lower()):
            by_scene[shot.split("/")[0]] += [(f"{shot} {f}", have[f], nearest(old.get(key), f)) for f in fs]
        else:
            f = min(have, key=lambda f: abs(f - max(have) * 0.6))
            plain.append((f"{shot} {f}", have[f], nearest(old.get(key), f)))
    for scene, m in by_scene.items():
        emit(f"movies/{scene}", m, 2, 2, 1)
    emit("plain/shots", plain, 4, 1, 2)
    return seen


def cover_logs(seen):
    """work/qa/cover/<run>/log.txt with a TEXT line per picture the run loaded, and build/strings.tsv, for textcover.py."""
    pics, _ = marker.numbered()
    rows = {r[0]: r for r in gfx.table(gfx.ROWS)}
    use = {n: p for n, p in pics.items() if rows[p.id][3] != "no"}
    (REPO / "build/strings.tsv").write_text("".join(f"{p.png.removesuffix('.png')}\t{n:x}\n" for n, p in use.items()),
                                            encoding="utf-8", newline="\n")
    shutil.rmtree(COVER, ignore_errors=True)
    kept = {i for i, _ in rows.items()} - set(letter.operations())
    up = story.shown()
    logs = {"movies": [n for n, p in use.items() if p.id in seen or p.id in kept and up.get(p.id)]}
    for name in runs():
        files = {line.split(" ", 1)[1].removeprefix("data/").lower() for line in text(RAW / "en" / name / "log.txt").splitlines()
                 if line.startswith(("FILE ", "TEX "))}
        bare = {Path(f).stem for f in files}
        files |= {f + "_" for f in files}  # the game names compressed files without their last letter
        logs[name] = [n for n, p in use.items() if (Path(p.file).stem.lower() in bare if p.kind in ("tex", "model")
                                                    else p.tiles.lower() in files and p.map.lower() in files)]
    for name, numbers in logs.items():
        (COVER / name).mkdir(parents=True)
        (COVER / name / "log.txt").write_text("".join(f"TEXT {n:x}\n" for n in numbers), encoding="utf-8", newline="\n")


def sheets(parts=()):
    made, jobs = set(), []

    def emit(name, moments, cols, zoom, lines):
        for i, cells in enumerate(pack(moments, cols, lines), 1):
            made.add(OUT / f"{name}_{i:03d}.png")
            jobs.append((OUT / f"{name}_{i:03d}.png", cells, cols, zoom))
    missing, all_runs = [], runs()
    for name in wanted(all_runs, parts):
        n = all_runs[name][-1]
        en, jp = stills(RAW / "en" / name), stills(RAW / "jp" / name)
        if not all((RAW / lang / name / "done").exists() for lang in ROMS):
            missing.append(name)
            continue
        song = name.startswith("songs/")
        moments = [(f"{name} {f}", en[f], jp.get(f) or nearest(jp, f)) for f in pick(en, n, song)]
        emit(name, moments, *((3, 1, 2) if song else (2, 2, 1)))
    seen = movie_sheets(emit) if not parts or wanted(["movies/", "plain/"], parts) else None
    # every old sheet goes first: if drawing fails, no picture of an earlier build is left to be judged
    for p in OUT.rglob("*.png"):
        if wanted([p.relative_to(OUT).as_posix()], parts):
            p.unlink()
    with concurrent.futures.ThreadPoolExecutor(4) as pool_:
        list(pool_.map(lambda j: draw(*j), jobs))
    if not parts:
        cover_logs(seen)
    count = collections.Counter(p.parent.name for p in made)
    print(f"{len(made)} sheets: {', '.join(f'{k} {v}' for k, v in sorted(count.items()))}")
    if missing:
        print(f"not run yet, so left out (tour.py run): {' '.join(missing)}")
    return 1 if missing else 0


def tool(script, *args):
    return subprocess.run([sys.executable, "-X", "utf8", f"{SCRIPTS}/{script}", *map(str, args)], cwd=REPO).returncode


def cover():
    return tool("textcover.py", COVER, REPO / "build/strings.tsv", "--waive", WAIVED)


def centred():
    """[(run, x,y,w,h inside one button, ink R,G,B, what)] of script/centred.tsv"""
    return [line.split("\t") for line in CENTRED.read_text(encoding="utf-8").splitlines() if line and line[0] != "#"]


def boxes():
    """The skill's inkbox.py on every centred button, in the last screenshot of its run; the original's margins beside it."""
    bad = 0
    for name, rect, ink, what in centred():
        got = {}
        for lang in ROMS:
            shots = stills(RAW / lang / name)
            r = subprocess.run([sys.executable, "-X", "utf8", f"{SCRIPTS}/inkbox.py", str(shots[max(shots)]), rect, "--ink", ink, "--diff", "60"],
                               capture_output=True, text=True)
            got[lang] = r.returncode, (r.stdout.strip().split("): ")[-1] or r.stderr.strip()[-200:])
        bad += got["en"][0] != 0
        print(f"{'BAD' if got['en'][0] else 'ok '} {name} {what}: {got['en'][1]}   (original: {got['jp'][1]})")
    return 1 if bad else 0


def review(parts, passes, jobs):
    manifest, verdicts, chunks = QA / "manifest.tsv", QA / "verdicts", QA / "chunks"
    if tool("qa_gate.py", "init", manifest, OUT, "--glob", "*.png", "--build", view.ROM.relative_to(REPO)):
        return 1
    shutil.rmtree(chunks, ignore_errors=True)
    tool("qa_gate.py", "todo", manifest, verdicts, "--size", 48, "--out-dir", chunks)
    files = []
    for f in sorted(chunks.glob("*.txt")):
        rows = [r for r in f.read_text(encoding="utf-8").splitlines() if not parts or any(p in r.split("\t")[0] for p in parts)]
        if rows:
            f.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
            files.append(f)
    if not files:
        print("every sheet has a current verdict")
        return 0
    # vqa.py writes its verdicts at its end: one run per chunk, so that a run that dies loses no more than the chunks it was at
    with concurrent.futures.ThreadPoolExecutor(max(jobs // 2, 1)) as pool_:
        return max(pool_.map(lambda f: tool("vqa.py", AGENT, f, "--verdicts", verdicts, "--brief", "docs/visual-qa-brief.md",
                                            "--glossary", "glossary.md", "--jobs", min(jobs, 2), "--passes", passes), files))


MENU_TOPICS = [  # who repairs what in gfx/letters/menu.tsv: (name, what the sheet's name has in it); the first that fits
    ("ranks", r"rankup|rank|records"),
    ("play", r"flow/(clear|close|play)|/(result|pause|captain|cheer_|easy|spin|versus|coop|lessons|credits|replay|review|attract"
             r"|link_play|link_result|link_replay)"),
    ("buttons", r"/(options|\w*gallery|glry|hiscr|demo|config|logo|title|setup|option|moption|m_ghost|link_role)"),
    ("maps", "")]


def owner(sheet):
    """The letters file that most of a sheet's text comes from; for the menus with a topic, menu_<topic>"""
    if m := re.match(r"movies/(\w+?)_\d+$", sheet):
        return m[1].lower()
    if m := re.match(r"(?:flow|songs)/(?:intro_|over_|play_)?OS(B?)(\d+)", sheet):
        return f"s{m[1].lower()}{int(m[2]):02d}"
    if m := re.match(r"flow/(block|bonus)_", sheet):
        return m[1]
    if re.match("flow/over_|more/review_", sheet):  # they play the first stage
        return "s01"
    return "menu_" + next(name for name, what in MENU_TOPICS if re.search(what, sheet))


def issues():
    """The sheets that qa_gate.py counts as not ok, as findings files work/qa/repairs/<owner>.txt for the agents of
    docs/graphics-brief.md. Run it after `review`."""
    got = subprocess.run([sys.executable, "-X", "utf8", f"{SCRIPTS}/qa_gate.py", "check", str(QA / "manifest.tsv"), str(QA / "verdicts")],
                         cwd=REPO, capture_output=True, text=True, encoding="utf-8").stdout
    by, now = collections.defaultdict(list), list(OUT.rglob("*.png"))
    for sheet, note in re.findall(r"^ISSUE\s+(\S+)\s+(.*?)\s*(?:\([^()]*\.tsv:\d+\))?$", got, re.M):
        by[owner(sheet)].append(f"work/qa/tour/{sheet}.png\t{note}\n")
    shutil.rmtree(QA / "repairs", ignore_errors=True)
    (QA / "repairs").mkdir(parents=True)
    for name, rows in by.items():
        (QA / f"repairs/{name}.txt").write_text("".join(rows), encoding="utf-8", newline="\n")
    print(f"{sum(map(len, by.values()))} of {len(now)} sheets: {', '.join(f'{k} {len(v)}' for k, v in sorted(by.items()))}")
    return 0


def check():
    """Phase 8's check: smoke, a verdict for every sheet of the build as it is now, every picture shown, buttons centred."""
    smoke = tool("emu.py", view.ROM, "--out", QA / "smoke", "--route", REPO / "tools/routes/boot.txt", "--smoke")
    gate = tool("qa_gate.py", "check", QA / "manifest.tsv", QA / "verdicts", "--polish", REPO / "docs/polish.md")
    codes = {"smoke": smoke, "verdicts": gate, "coverage": cover(), "centred buttons": boxes()}
    print("PASS" if not any(codes.values()) else f"FAIL: {', '.join(k for k, c in codes.items() if c)}")
    return 1 if any(codes.values()) else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("run", "sheets", "cover", "boxes", "review", "issues", "check"))
    ap.add_argument("parts", nargs="*")
    ap.add_argument("--passes", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    if a.cmd == "review":
        return review(a.parts, a.passes, a.jobs)
    if a.cmd in ("run", "sheets"):
        return {"run": run, "sheets": sheets}[a.cmd](a.parts)
    return {"cover": cover, "boxes": boxes, "issues": issues, "check": check}[a.cmd]()


if __name__ == "__main__":
    sys.exit(main())
