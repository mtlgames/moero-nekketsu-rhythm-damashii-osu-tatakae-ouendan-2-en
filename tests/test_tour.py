"""Phase 8: the QA tour's own files agree. The tour itself: tools/tour.py; its gate: qa_gate.py check work/qa/manifest.tsv."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/debug")]

import tour  # noqa: E402


def test_every_scene_of_the_debug_tool_is_toured():
    scenes = {r[0] for r in tour.scene_rows()}
    toured = tour.runs()
    assert scenes <= {scene for scene, *_ in toured.values()}
    assert {"good", "bad", "extra"} <= {n.rsplit("_", 1)[-1] for n in toured if n.startswith("songs/")}


def test_options_are_known_to_the_scripts():
    lua = "".join((ROOT / "tools/debug" / f).read_text(encoding="utf-8") for f in ("warp.lua", "tourlog.lua"))
    for name, (_, _, options, _, _) in tour.runs().items():
        for option in options:
            assert re.search(rf"\b{option}\b", lua), (name, option)


def test_centred_boxes_name_toured_runs():
    toured = tour.runs()
    for run, rect, ink, _ in tour.centred():
        assert run in toured and len(rect.split(",")) == 4 and len(ink.split(",")) == 3, run


def test_every_sheet_has_a_letters_file():
    """tour.py issues: whose repair is it?"""
    files = {p.stem for p in (ROOT / "gfx/letters").glob("*.tsv")}
    for sheet in [f"{run}_001" for run in tour.runs()] + ["movies/s05_010", "movies/sb01_002", "movies/block_026"]:
        name = tour.owner(sheet)
        assert name in files or name.startswith("menu_"), sheet
    assert [tour.owner(s) for s in ("flow/intro_OS05_001", "songs/OSB01_good_002", "movies/s05_010", "flow/rankup_04_001", "menus/title_001")] == \
        ["s05", "sb01", "s05", "menu_ranks", "menu_buttons"]


def test_waived_pictures_have_a_reason():
    for line in tour.WAIVED.read_text(encoding="utf-8").splitlines():
        assert line.startswith("#") or len(line.split("\t")) == 2 and line.split("\t")[1].strip(), line
