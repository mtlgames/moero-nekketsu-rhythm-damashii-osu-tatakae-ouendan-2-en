"""Phase 2: the debug tool's own files agree. The in-game check is tools/debug/check.py."""
import hashlib
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/debug")]

import movies  # noqa: E402
import save  # noqa: E402

# the file DeSmuME kept after the game's first boot on an empty chip
FRESH_SHA1 = "6234dea19a46b01365ff50d5ff9eaa5086df2dce"


def test_scene_list_is_well_formed():
    lines = (ROOT / "tools/debug/scenes.tsv").read_text(encoding="utf-8").splitlines()
    rows = [line.split("\t") for line in lines if line and not line.startswith("#")]
    assert len(rows) > 200 and len({r[0] for r in rows}) == len(rows)
    for r in rows:
        assert len(r) == 3 and re.fullmatch(r"[0-9A-Fa-f]+=[0-9A-Fa-f]{2}", r[1]) and int(r[2]) > 0, r


def test_fresh_save_matches_the_games_own():
    raw = save.build()
    assert hashlib.sha1(raw).hexdigest() == FRESH_SHA1
    assert save.read(raw) == {}


def test_edited_saves_read_back_and_damage_is_seen():
    for data in save.CASES.values():
        assert (0, 0) in save.read(data)
    assert len(save.read(save.CASES["stress_everything"])) == 19 * 4
    for at in (0x20, save.MIRROR + 5):
        bad = bytearray(save.CASES["stress_first"])
        bad[at] ^= 1
        with pytest.raises(ValueError):
            save.read(bytes(bad))


def test_every_listed_shot_exists():
    if not (movies.DATA / "mov").is_dir():
        pytest.skip("run tools/nitro.py unpack")
    have = {n.lower() for n in movies.shots()}
    assert not {n for names in movies.lists().values() for n in names if n.lower() not in have}
