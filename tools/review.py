"""Reviews by the review agent (docs/decisions.md D8), several at a time.

  python -X utf8 tools/review.py story [CHAPTER..] [--jobs 5]   review the chapters without a current verdict (or these:
                                                 parts of file names); reports in work/qa/story/reports/
Afterwards: qa_gate.py verdict REPORT CHAPTER.tsv for each, fix, run it again. Gate: tests/test_script.py.

  python -X utf8 tools/review.py pictures [PART..] [--jobs 8] [--passes 1]   original and English of every lettered
        picture side by side (preview.py pairs), judged by docs/pictures-brief.md: Japanese left over, cut-off English,
        reading order, damaged art. Only pictures that changed since their verdict (PART: only ids with this in them).
        Prints the issues; verdicts in work/qa/pictures/verdicts/. Fix, run it again. Gate: tests/test_pictures.py.
"""
import argparse
import concurrent.futures
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from preview import pair_name
from skill import SKILL

REPO = Path(__file__).resolve().parent.parent
STORY = REPO / "work/qa/story"
PICTURES = REPO / "work/qa/pictures"
AGENT = "antigravity:gemini-4-neon-high"
SCRIPTS = Path(SKILL) / "scripts"


def run(*args, **kw):
    return subprocess.run([sys.executable, "-X", "utf8", *map(str, args)], cwd=REPO, text=True, encoding="utf-8", **kw)


def chapters():
    """Write the chapter files and the manifest; {chapter file: [scenes]}."""
    if run("tools/batches.py", "chapters").returncode:
        sys.exit("tools/batches.py chapters failed")
    run(SCRIPTS / "qa_gate.py", "init", STORY / "manifest.tsv", STORY / "chapters", "--glob", "*.txt")
    scenes = re.findall(r"^scenes: (.+)$", (REPO / "docs/synopsis.md").read_text(encoding="utf-8"), re.M)
    files = sorted((STORY / "chapters").glob("*.txt"))
    return dict(zip(files, (s.split() for s in scenes), strict=True))


def review(chapter, scenes):
    sheets = [p.relative_to(REPO).as_posix() for s in scenes for p in sorted((REPO / "work/story").glob(f"{s}_*.png"))]
    prompt = (f"Read docs/story-reviewer-brief.md and follow it for the chapter {chapter.relative_to(REPO).as_posix()}.\n"
              f"Its scene sheets: {' '.join(sheets)}\n")
    before = STORY / "round1" / f"{chapter.stem}.md"
    if before.exists():
        prompt += (f"This is a second round. The findings of the first, {before.relative_to(REPO).as_posix()}, were ruled on since: check "
                   "that the serious ones are settled, then judge the text as it is now. A part `~` stays as drawn on purpose, and "
                   "some lines were shortened because their picture has no more room.\n")
    report = STORY / "reports" / f"{chapter.stem}.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    p = run(SCRIPTS / "review_agent.py", AGENT, "--out", report, input=prompt, capture_output=True)
    ok = report.exists() and "### Assessment" in report.read_text(encoding="utf-8")
    return chapter.stem, "done" if ok else f"FAILED (exit {p.returncode}): {(p.stdout + p.stderr)[-300:]}"


def times(names):
    """Lines for the brief: which of these pictures (pair names) hold texts that come up one after the other. The first text may
    have been on the screen before, drawn by another picture (s07/KNB_07_GD)."""
    import gfx
    import order
    where, shots, out = order.appearances(), order.texts(), []
    ops = order.letter.operations()
    for pic in {p.id: p for p in gfx.pictures()}.values():
        if pic.kind != "screen" or pair_name(pic.id) not in names:
            continue
        words = {op.text.replace("\\n", " ") for op in ops.get(pic.id, ()) if op.op == "text"}
        for shot, screen in sorted({w[:2] for w in where.get((pic.map.lower(), pic.tiles.lower()), ())}):
            start = {}
            for t in shots.get(shot, ()):
                if t.screen == screen and t.words in words:
                    start[t.words] = min(t.start, start.get(t.words, t.start))
            if start and max(start.values()) - min(start.values()) >= order.LATE:
                out.append(f"- {pair_name(pic.id)}: " + ", ".join(f'"{w}" at frame {t}' for w, t in sorted(start.items(), key=lambda k: k[1])))
                break
    return out


def pictures(parts, jobs, passes, again=False):
    if run("tools/preview.py", "pairs", *parts).returncode:
        return 1
    parts = [pair_name(p) for p in parts]
    gate, manifest = SCRIPTS / "qa_gate.py", PICTURES / "manifest.tsv"
    run(gate, "init", manifest, PICTURES / "pairs", "--glob", "*.png", check=True)
    chunks = PICTURES / "chunks"
    shutil.rmtree(chunks, ignore_errors=True)
    run(gate, "todo", manifest, PICTURES / "verdicts", "--size", "40", "--out-dir", chunks, capture_output=True)
    files = sorted(chunks.glob("*.txt"))
    if again:
        for f in files:
            f.unlink()
        chunks.mkdir(parents=True, exist_ok=True)
        files = [chunks / f"again_{int(time.time())}.txt"]  # a new name: the newest verdict counts
        files[0].write_text("".join(f"{p.stem}\t{p.as_posix()}\n" for p in sorted((PICTURES / "pairs").glob("*.png"))),
                            encoding="utf-8", newline="\n")
    for f in files:
        rows = [row for row in f.read_text(encoding="utf-8").splitlines() if not parts or any(p in row for p in parts)]
        f.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    files = [f for f in files if f.read_text(encoding="utf-8").strip()]
    if not files:
        print("every picture has a current verdict")
        return 0
    brief = PICTURES / "brief.md"
    late = times({row.split("\t")[0] for f in files for row in f.read_text(encoding="utf-8").splitlines()})
    brief.write_text((REPO / "docs/pictures-brief.md").read_text(encoding="utf-8") + "\nTimes:\n" + "\n".join(late or ["- none"]) + "\n",
                     encoding="utf-8", newline="\n")
    bad = run(SCRIPTS / "vqa.py", AGENT, *files, "--verdicts", PICTURES / "verdicts", "--brief", brief,
              "--batch", "10", "--jobs", jobs, "--passes", passes).returncode
    for f in files:
        verdict = PICTURES / "verdicts" / f"{f.stem}.tsv"
        for line in verdict.read_text(encoding="utf-8").splitlines() if verdict.exists() else ():
            if "\tissue" in line:
                print(line)
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["story", "pictures"])
    ap.add_argument("chapters", nargs="*")
    ap.add_argument("--jobs", type=int)
    ap.add_argument("--passes", type=int, default=1)
    ap.add_argument("--again", action="store_true", help="pictures: judge PART again, unchanged or not (after an edit of the brief)")
    a = ap.parse_args()
    if a.what == "pictures":
        if a.again and not a.chapters:
            ap.error("--again needs a PART")
        return pictures(a.chapters, a.jobs or 8, a.passes, a.again)
    a.jobs = a.jobs or 5
    todo = {c: s for c, s in chapters().items() if not a.chapters or any(n in c.name for n in a.chapters)}
    if not a.chapters:
        left = run(SCRIPTS / "qa_gate.py", "todo", STORY / "manifest.tsv", STORY / "verdicts", "--size", "1", capture_output=True)
        todo = {c: s for c, s in todo.items() if c.name in left.stdout}
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        for job in concurrent.futures.as_completed([pool.submit(review, c, s) for c, s in todo.items()]):
            name, result = job.result()
            bad += result != "done"
            print(name, result, flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
