"""Phase 7: no sentence cut over two bubbles reads backwards, and no text changes its bubble in a shot (decision D15)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import order

LEFT, RIGHT = (0, 40, 50, 100), (200, 30, 250, 90)


def shot(*texts):
    """One shot of (words, box, first frame, picture)"""
    return {"s99/TEST": [order.Text(words, start, 300, "B", box, pic) for words, box, start, pic in texts]}


def found(*texts):
    return [why for _, why, *_ in order.check(shot(*texts))]


def test_finds_the_faults_of_the_second_review():
    assert found(("Wooow!! I look like...", RIGHT, 0, "a"), ("...a romance manga heroine!!", LEFT, 0, "a")) == ["reads backwards"]
    assert found(("Thank you...", RIGHT, 0, "a"), ("Thank you...", LEFT, 30, "b")) == ["jumps to another place"]


def test_passes_what_reads_right():
    assert not found(("Wooow!! I look like...", LEFT, 0, "a"), ("...a romance manga heroine!!", RIGHT, 0, "a"))
    assert not found(("Thank you...", RIGHT, 0, "a"), ("...Mister Sumo!!", LEFT, 30, "b"))  # one after the other
    assert not found(("Heh", RIGHT, 0, "a"), ("Still too easy!", LEFT, 0, "a"))


@pytest.mark.skipif(not (ROOT / "work/unpacked/data/mov").is_dir(), reason="needs tools/nitro.py unpack")
def test_every_shot_reads_in_order(monkeypatch):
    shots = order.texts()
    assert len(shots) > 1000 and any(t.screen == "A" and t.id.endswith("obj_m.cells") for ts in shots.values() for t in ts)
    assert not order.check(shots)
    listed = set(order.OK)
    monkeypatch.setattr(order, "OK", {})
    assert {(name, a.words, b.words) for name, _, a, b in order.check(shots)} == listed, "an accepted case is gone"
