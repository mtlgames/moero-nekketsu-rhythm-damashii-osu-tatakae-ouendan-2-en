"""Phase 7: every lettered picture, as it is now, was compared with its original by a reviewer and passed: no Japanese left
beside the English, nothing cut off, captions in reading order (tools/review.py pictures)."""
import collections
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import story
from skill import SKILL

FOLDER = ROOT / "work/qa/pictures"


def run(*args):
    r = subprocess.run([sys.executable, "-X", "utf8", *map(str, args)], cwd=ROOT, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout


def test_every_kept_part_has_a_reason():
    lines = (ROOT / "script/keep_parts.tsv").read_text(encoding="utf-8").splitlines()[1:]
    reasons = collections.Counter(line.split("\t")[0] for line in lines if line.split("\t")[2])
    kept = collections.Counter({r["id"]: r["en"].split().count("~") for r in story.rows() if "~" in r["en"].split()})
    assert reasons == kept


def test_only_listed_signs_are_under_11_pixels():
    """Dialogue and captions never are (decision D13). script/small_text.tsv lists the signs and labels, each with a reason."""
    import tidy
    lines = (ROOT / "script/small_text.tsv").read_text(encoding="utf-8").splitlines()
    assert lines[0] == "id\ttext\treason"
    rows = [line.split("\t") for line in lines[1:]]
    assert all(len(r) == 3 and r[2].strip() for r in rows)
    listed = [tuple(r[:2]) for r in rows]
    assert len(set(listed)) == len(listed)
    drawn = tidy.small()
    assert not {k: v for k, v in drawn.items() if k not in listed}, "drawn under 11 pixels, not listed as a sign"
    assert not set(listed) - set(drawn), "listed, but no longer small"


@pytest.mark.skipif(not (ROOT / "work/unpacked/data/mov").is_dir(), reason="needs tools/nitro.py unpack")
def test_no_text_runs_off_the_screen():
    run("tools/offscreen.py")


@pytest.mark.skipif(not (FOLDER / "verdicts").is_dir(), reason="the reviews are not in the repo (work/)")
def test_every_picture_has_a_current_ok():
    run("tools/preview.py", "pairs")
    gate = Path(SKILL) / "scripts/qa_gate.py"
    run(gate, "init", FOLDER / "manifest.tsv", FOLDER / "pairs", "--glob", "*.png")
    run(gate, "check", FOLDER / "manifest.tsv", FOLDER / "verdicts")
