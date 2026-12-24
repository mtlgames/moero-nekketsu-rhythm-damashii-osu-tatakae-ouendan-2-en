"""tools/fresh.py: a fix makes exactly the screenshots stale that load what it changed."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/debug")]

import fresh  # noqa: E402

BUILT = ROOT / "build/osu-tatakae-ouendan-2_en.nds"
pytestmark = pytest.mark.skipif(not (ROOT / "work/unpacked/data/mov").is_dir() or not BUILT.exists(), reason="needs the ROM and a build")
SPRITE = "data/2d/mv/s12/pla_nl/obj_s.ncgr_"


@pytest.fixture(scope="module")
def now():
    return fresh.parts(str(BUILT))


def test_only_the_shots_with_the_changed_picture_are_stale(now):
    assert SPRITE in now
    old = {**now, SPRITE: "another"}
    assert fresh.stale_shots(fresh.shot_files(), old, now) == {"s12/PLA_NL", "s12/PLB_NL"}
    assert not fresh.stale_shots(fresh.shot_files(), now, now)


def test_the_players_own_label_is_on_every_shot(now):
    for label in ("data/3d/pause.ntft_", "data/3d/touch_s.ntft_"):
        assert label in now
        old = {**now, label: "another"}
        assert fresh.stale_shots(fresh.shot_files(), old, now) == set(fresh.shot_files())
        assert fresh.stale_run("SHOT s12/PLA_NL\n", old, now)
        assert not fresh.stale_run("FILE data/2d/menu/option_bg_b.NCGR\n", old, now)


def test_changed_code_or_an_unknown_build_makes_all_stale(now):
    everything = set(fresh.shot_files())
    assert fresh.stale_shots(everything, {}, now) == everything
    assert fresh.stale_shots(everything, {**now, "code": "another"}, now) == everything


def test_runs_go_by_the_files_in_their_log(now):
    old = {**now, SPRITE: "another", "data/3d/achieve.ntft_": "another"}
    assert fresh.stale_run("SHOT s12/PLA_NL\n", old, now)
    assert fresh.stale_run("FILE data/2d/mv/s12/PLA_NL/obj_s.NCGR\n", old, now)
    assert fresh.stale_run("TEX achieve\n", old, now)
    assert not fresh.stale_run("SHOT s01/OP_01_02\nFILE data/2d/menu/option_bg_b.NCGR\n", old, now)
